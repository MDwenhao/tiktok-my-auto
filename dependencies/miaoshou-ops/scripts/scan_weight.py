#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
定价前重量校验：扫描妙手 TikTok 采集箱未发布商品，按品类判断重量是否离谱。

为什么必须跑：1688 采集过来的重量经常是错的（实测有"1 克的带齿梳发笔"）。
定价模板是按重量算运费的，重量错 = 售价错 = 每单亏钱。
正确顺序：先核准重量 → 再跑定价 → 再改文案图片。

用法：
  python scan_weight.py                 # 扫描 MY 站全部未发布
  python scan_weight.py --site MY
  python scan_weight.py --json out.json # 同时保存原始数据
"""
import json, subprocess, tempfile, os, sys, re, argparse
from pathlib import Path

CDP = os.environ.get("MIAOSHOU_CDP", str(Path(__file__).resolve().parent / "cdp.mjs"))
TAB = os.environ.get("MIAOSHOU_TAB", "collect_box/items")
CDP_HTTP = os.environ.get("MIAOSHOU_CDP_HTTP", "http://127.0.0.1:9222")
ERP_URL = "https://erp.91miaoshou.com/tiktok/collect_box/items"

PULL_JS = """(async () => {
  const r = await fetch('/api/platform/tiktok/move/collect_box/searchCollectBoxDetail', {
    method: 'POST', credentials: 'include',
    headers: {'Content-Type':'application/x-www-form-urlencoded'},
    body: 'claimPublishShopStatus=published&titleType=multi&remarkType=multi&status=notPublished&filterCidSite=%s&pageNo=1&pageSize=200'
  });
  const j = await r.json();
  return (j.detailList || []).map(x => ({
    id: String(x.collectBoxDetailId),
    src: String(x.sourceItemId || ''),
    title: x.title || '',
    price: x.price,
    weight: x.weight,
    minSkuW: x.minSkuWeight,
    maxSkuW: x.maxSkuWeight,
    my: (x.siteMinSkuPriceMap || {}).MY || null
  }));
})()"""

# (正则, 下限g, 上限g, 品类名)
RULES = [
    (r'泡泡染|小包装染', 30, 80, '小包装染发'),
    (r'发笔|美发笔|眉笔|眼线|粉饼|口红|唇釉|唇蜜|睫毛膏|修容|高光|腮红|遮瑕|卧蚕|染眉|隔离|防晒|护甲|唇霜',
     10, 150, '小件彩妆/笔类'),
    (r'染发|染剂|染膏', 80, 300, '染发膏/剂'),
    (r'帽|围巾|手套|袜', 50, 600, '服饰配件'),
    (r'背心|马甲', 100, 800, '服饰'),
    (r'收纳|储物|挂袋', 100, 1000, '收纳'),
    (r'保温杯|水杯|杯子|瓶', 200, 1200, '杯具'),
    (r'钥匙扣|挂饰|链条', 5, 100, '小饰品'),
    (r'眼影', 20, 300, '眼影盘'),
    (r'粉底|气垫|BB霜', 30, 200, '底妆'),
    (r'面膜|泥膜', 50, 500, '面膜'),
    (r'模特|假人|人台', 500, 8000, '大件道具'),
    (r'剃须|刮胡|理发', 50, 400, '电器工具'),
]
DEFAULT_RULE = (5, 3000, '未识别品类')


def pick_rule(title):
    for pat, lo, hi, name in RULES:
        if re.search(pat, title):
            return lo, hi, name
    return DEFAULT_RULE


def _run_cdp(js_path):
    return subprocess.run(
        ['node', CDP, TAB, 'eval', js_path, '--timeout=40000'],
        capture_output=True, text=True, encoding='utf-8', timeout=120,
    )


def _ensure_tab():
    """采集箱标签页不在/冻结时，自动开一个新的（脚本不依赖人工先打开页面）"""
    import urllib.request
    try:
        with urllib.request.urlopen(f'{CDP_HTTP}/json/list', timeout=5) as r:
            pages = json.load(r)
    except Exception as e:
        raise RuntimeError(f'连不上 Chrome 调试端口 9222：{e}')
    if any(p.get('type') == 'page' and TAB in p.get('url', '') for p in pages):
        return False
    req = urllib.request.Request(f'{CDP_HTTP}/json/new?{ERP_URL}', method='PUT')
    urllib.request.urlopen(req, timeout=8).read()
    import time
    time.sleep(9)
    return True


def pull(site):
    _ensure_tab()
    js = PULL_JS % site
    fd, path = tempfile.mkstemp(suffix='.js', text=True)
    os.close(fd)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(js)
    try:
        out = _run_cdp(path)
        txt = (out.stdout or '').strip()
        if not txt or 'no-tab-matched' in txt:
            _ensure_tab()
            out = _run_cdp(path)
            txt = (out.stdout or '').strip()
        if not txt:
            raise RuntimeError((out.stderr or 'no output')[:300])
        return json.loads(txt)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default='MY')
    ap.add_argument('--json', default=None)
    a = ap.parse_args()

    rows = pull(a.site)
    if isinstance(rows, dict):
        print('拉取失败:', json.dumps(rows, ensure_ascii=False)[:300])
        return 1
    if a.json:
        json.dump(rows, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    bad, warn, ok = [], [], []
    for x in rows:
        w = x.get('weight')
        try:
            g = float(w) * 1000
        except (TypeError, ValueError):
            bad.append((x, '无重量', DEFAULT_RULE))
            continue
        lo, hi, cat = pick_rule(x['title'])
        if g <= 0:
            bad.append((x, '重量为 0', (lo, hi, cat)))
        elif g < lo:
            (bad if g < lo / 3 else warn).append((x, f'{g:.0f}g < 下限{lo}g', (lo, hi, cat)))
        elif g > hi:
            (bad if g > hi * 3 else warn).append((x, f'{g:.0f}g > 上限{hi}g', (lo, hi, cat)))
        else:
            ok.append((x, f'{g:.0f}g', (lo, hi, cat)))

    print(f'站点 {a.site} | 未发布商品 {len(rows)} 条')
    print(f'  ✅ 正常 {len(ok)}   ⚠️ 可疑 {len(warn)}   ❌ 明显错误 {len(bad)}')
    print()

    for tag, group in (('❌ 明显错误（定价前必须修）', bad), ('⚠️ 可疑（建议人工确认）', warn)):
        if not group:
            continue
        print(tag)
        for x, why, (lo, hi, cat) in group:
            price = f"¥{x.get('price')}" if x.get('price') else '-'
            my = f"MYR {x.get('my')}" if x.get('my') else '未定价'
            print(f"  {x['id']} | {x['title'][:26]:<26} | {why:<18} | 合理 {lo}~{hi}g | {cat} | 成本{price} | {my}")
        print()

    if bad or warn:
        print('→ 修重量用：save 接口改 weight 字段（每个 SKU 的 weight 也要同步改）')
        print('→ 重量改完必须重跑定价（模板只在点「应用」那一刻读一次重量）')
    else:
        print('→ 全部通过，可以直接跑定价')
    return 0


if __name__ == '__main__':
    sys.exit(main())
