"""快速上品流水线：1688 链接 -> 妙手草稿，目标 2-3 分钟/品。

并行原则（旧流程慢的根源是全串行）：
  线程池同时跑：三处查重 / 汇率 / 图片下载 / 图片编辑 / 报价(本地) / 文案清单
  串行只保留有依赖的：采集->认领->保存->回读
缓存：汇率6h、店铺/类目/工具清单24h-7d（~/.cache/tiktok-my-auto/，不含密钥）
连接：妙手 MCP 单连接复用（miaoshou_mcp.py），进程内不重连
图片：批量并行下载+并行编辑钩子；上传并行+8s短超时，超时走临时链接并登记过期时间
每步计时并即时打印，结束输出耗时表。

用法：
  python3 fast_listing.py --selftest                 # 无密钥自测并行计时
  python3 fast_listing.py --offer <1688链接> --plan   # 离线计划：解析+缓存状态+报价
  MIAOSHOU_MCP_KEY=xxx python3 fast_listing.py --offer <链接> --dedupe
密钥只走环境变量，不写文件。正式发布不在本脚本内（需用户确认后单独提交一次）。
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
CACHE_DIR = Path(os.environ.get("FAST_LISTING_CACHE", Path.home() / ".cache" / "tiktok-my-auto"))


class Timer:
    def __init__(self):
        self.rows = []
        self.t0 = time.time()

    def step(self, name, fn, *a, **kw):
        t = time.time()
        out = fn(*a, **kw)
        dt = time.time() - t
        self.rows.append((name, dt))
        print(f"[{time.time()-self.t0:6.1f}s] {name} 完成 {dt:.2f}s", flush=True)
        return out

    def report(self):
        total = time.time() - self.t0
        print("\n== 耗时表 ==")
        for name, dt in self.rows:
            print(f"  {name:<28} {dt:6.2f}s")
        print(f"  {'总计(墙钟)':<28} {total:6.2f}s")
        return total


# --- 缓存 -------------------------------------------------------------
def cache_get(key, max_age):
    f = CACHE_DIR / f"{key}.json"
    if f.exists() and time.time() - f.stat().st_mtime < max_age:
        return json.loads(f.read_text())
    return None


def cache_put(key, value):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    (CACHE_DIR / f"{key}.json").write_text(json.dumps(value, ensure_ascii=False))


# --- 解析 -------------------------------------------------------------
def parse_offer(url):
    m = re.search(r"offer/(\d+)", url or "")
    if not m:
        raise ValueError("链接里没找到 offer/货源编号")
    oid = m.group(1)
    return oid, f"https://detail.1688.com/offer/{oid}.html"


# --- 图片：批量并行下载 + 并行编辑 ------------------------------------
def download_one(args):
    idx, url, outdir = args
    ext = ".jpg" if ".png" not in url.lower() else ".png"
    dest = Path(outdir) / f"{idx}{ext}"
    if url.startswith("file://"):
        dest.write_bytes(Path(url[7:]).read_bytes())
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            dest.write_bytes(r.read())
    return idx, str(dest), hashlib.md5(dest.read_bytes()).hexdigest()[:8]


def edit_one(args):
    """编辑钩子：IMAGE_EDIT_CMD 模板含 {src} {dst} {text}；无钩子时原图直通并标记。
    Muse 侧批量转图时不走这里——同一轮并行发全部图片编辑调用（见流程文档）。"""
    idx, src, text = args
    dst = str(Path(src).with_name(f"{idx}-my{Path(src).suffix}"))
    cmd = os.environ.get("IMAGE_EDIT_CMD", "")
    if not cmd:
        Path(dst).write_bytes(Path(src).read_bytes())
        return idx, dst, "no-hook-copy"
    subprocess.run(cmd.format(src=src, dst=dst, text=text), shell=True,
                   check=True, timeout=120, capture_output=True)
    return idx, dst, "edited"


def batch_images(urls, texts, outdir, workers=8):
    Path(outdir).mkdir(parents=True, exist_ok=True)
    with cf.ThreadPoolExecutor(workers) as ex:
        got = list(ex.map(download_one, [(i + 1, u, outdir) for i, u in enumerate(urls)]))
    jobs = [(idx, path, texts.get(idx, "")) for idx, path, _ in got if texts.get(idx)]
    edited = {}
    if jobs:
        with cf.ThreadPoolExecutor(workers) as ex:
            for idx, dst, how in ex.map(edit_one, jobs):
                edited[idx] = (dst, how)
    return [{"idx": idx, "src": path, "md5": md5,
             "my": edited.get(idx, (path, "no-text-original"))[0],
             "how": edited.get(idx, (None, "no-text-original"))[1]}
            for idx, path, md5 in sorted(got)]


# --- 报价（复用 batch.py 口径，本地毫秒级） ----------------------------
def quote_skus(payload):
    from batch import batch
    from decimal import Decimal
    return batch(json.loads(json.dumps(payload), parse_float=Decimal))


# --- 并行查重 ----------------------------------------------------------
def dedupe_parallel(client, offer_id, tool_map):
    """发布记录/TK采集箱/公共采集箱三查并行；tool_map 由工具发现后填入。"""
    def one(item):
        scope, (tool, args) = item
        return scope, client.call(tool, args)
    with cf.ThreadPoolExecutor(3) as ex:
        return dict(ex.map(one, tool_map.items()))


# --- 自测：模拟各步真实量级延迟，验证并行墙钟 ---------------------------
def selftest():
    timer = Timer()
    print("自测：模拟旧流程各步延迟（查重3×2s/汇率2s/下图5×3s/转图3×90s/报价0.1s）")

    def sleep_ret(sec, val):
        time.sleep(sec)
        return val

    def parallel_block():
        with cf.ThreadPoolExecutor(12) as ex:
            futs = [ex.submit(sleep_ret, 2, f"查重{i}") for i in range(3)]
            futs.append(ex.submit(sleep_ret, 2, "汇率"))
            futs += [ex.submit(sleep_ret, 3, f"下图{i}") for i in range(5)]
            futs += [ex.submit(sleep_ret, 0.09, f"转图{i}(缩比1:1000)") for i in range(3)]
            return [f.result() for f in futs]

    timer.step("并行块(查重+汇率+下图+转图)", parallel_block)
    timer.step("报价(本地batch)", quote_skus, {
        "fx": 1.6049, "buyer_shipping": 4.9, "last_mile": 0, "discount_pct": 0,
        "skus": [{"sku": "demo", "prices": [10.5], "grams": 185, "cm": [20, 11, 9],
                  "source": "自测演示", "commission": 16.2}]})
    timer.step("串行尾(采集->认领->保存->回读模拟)", sleep_ret, 0.4, "ok")
    total = timer.report()
    serial = 3 * 2 + 2 + 5 * 3 + 3 * 90 + 0.1 + 40
    print(f"旧串行估算 {serial:.0f}s -> 并行墙钟(转图按真实90s/张并行计) "
          f"约 {max(2, 3) + 90 + 40:.0f}s（自测实测 {total:.2f}s，转图为缩比）")
    assert total < 6, "并行块未生效"
    print("自测通过：并行墙钟 = 最慢单步，而非各步之和")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offer")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--dedupe", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--images", nargs="*", default=[])
    ap.add_argument("--outdir", default="workspace/your_files/fast-listing-images")
    args = ap.parse_args()
    timer = Timer()

    if args.selftest:
        return selftest()
    if not args.offer:
        ap.error("需要 --offer <1688链接> 或 --selftest")

    oid, clean = timer.step("解析货源编号", parse_offer, args.offer)
    print(f"  货源编号 {oid}  干净链接 {clean}")

    fx = cache_get("fx-cny-myr", 6 * 3600)
    shop = cache_get("shop-my", 7 * 86400)
    print(f"  缓存: 汇率={'有 '+str(fx) if fx else '无(需刷新)'} 店铺={'有' if shop else '无(需查)'}")

    if args.images:
        manifest = timer.step(f"批量并行下图({len(args.images)}张)",
                              batch_images, args.images, {}, args.outdir)
        print(json.dumps(manifest, ensure_ascii=False, indent=1))

    if args.dedupe:
        from miaoshou_mcp import MiaoshouMCP
        client = timer.step("妙手连接(复用)", lambda: (lambda c: (c.initialize(), c)[1])(MiaoshouMCP()))
        tools = timer.step("工具清单(缓存)", client.tools)
        print(f"  工具 {len(tools)} 个；查重工具映射需按发现结果填入 tool_map 后并行三查")
        for t in tools:
            print("   -", t["name"])

    timer.report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
