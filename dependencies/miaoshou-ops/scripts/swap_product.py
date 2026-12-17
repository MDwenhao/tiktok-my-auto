#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""妙手 TikTok 采集箱：标题/SKU/图片一键处理
流程：读原始JSON -> 图内文字翻译(zh->ms) -> 生成完整 payload -> save -> 回读校验
用法：
  python swap_product.py prepare <detailId> --title "..." --sku '{"旧值":"新值"}'   # 只生成 payload，不保存
  python swap_product.py run     <detailId> --title "..." --sku '{"旧值":"新值"}'   # 翻译+保存
"""
import argparse
import os
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# 可移植：以本脚本所在位置推导 skills 根目录（scripts 的父的父 = skills/）
SCRIPTS_DIR = Path(__file__).resolve().parent
BASE = Path(os.environ.get("MIAOSHOU_SKILLS_DIR", SCRIPTS_DIR.parent.parent))
EDIT = BASE / "miaoshou-erp-tiktok-product-edit/scripts/tiktok_collectbox.py"
IMG = BASE / "miaoshou-erp-tools/sub-skills/image-processing/scripts/miaoshou_image_processing.py"
# 临时文件目录：优先环境变量，否则用系统临时目录
WORK = Path(os.environ.get("MIAOSHOU_WORK", Path(tempfile.gettempdir()) / "miaoshou_ops"))
WORK.mkdir(parents=True, exist_ok=True)
PY = sys.executable


def load_detail(detail_id, site="MY"):
    out = WORK / f"raw_{detail_id}.json"
    r = subprocess.run([PY, str(EDIT), "--output", str(out), "detail", str(detail_id),
                        "--mode", "site", "--site", site],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not out.exists():
        print(r.stdout[-2000:], r.stderr[-2000:])
        raise SystemExit("读取详情失败")
    d = json.loads(out.read_text(encoding="utf-8"))
    return d["data"]["ossMd5"], d["data"]["siteCollectItemInfo"]


def collect_images(info):
    urls = []
    for u in info.get("imgUrls") or []:
        if u not in urls:
            urls.append(u)
    for m in re.findall(r'src="([^"]+)"', info.get("notes") or ""):
        if m not in urls:
            urls.append(m)
    for p in info.get("skuPropertyList") or []:
        for a in p.get("attrValueList") or []:
            u = a.get("imgUrl")
            if u and u not in urls:
                urls.append(u)
    return urls


def translate(urls, source="zh", target="ms", platform="aeAi", batch=6):
    mapping, failed = {}, []
    for i in range(0, len(urls), batch):
        chunk = urls[i:i + batch]
        cmd = [PY, str(IMG), "translate", "--source-lang", source, "--target-lang", target,
               "--platform", platform, "--confirm"]
        for u in chunk:
            cmd += ["--image-url", u]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        try:
            j = json.loads(r.stdout)
        except Exception:
            print("  ! 返回非JSON:", r.stdout[-500:], r.stderr[-500:])
            failed += chunk
            continue
        data = j.get("data") or {}
        for it in data.get("translateImageUrlResultList") or []:
            if it.get("result") == "success" and it.get("newImageUrl"):
                mapping[it["oriImageUrl"]] = it["newImageUrl"]
        for it in data.get("translateImageUrlErrorResultList") or []:
            failed.append(it.get("oriImageUrl"))
        done = len([u for u in chunk if u in mapping])
        print(f"  批次 {i//batch+1}: {done}/{len(chunk)} 成功")
    return mapping, failed


def build_payload(info, title, sku_map, mapping, attr_map=None):
    attr_map = attr_map or {}
    p = json.loads(json.dumps(info))  # deep copy
    if title:
        p["title"] = title
    # 平台校验：长宽高不得小于 1cm
    for k in ("packageLength", "packageWidth", "packageHeight"):
        try:
            p[k] = max(1.0, float(p.get(k) or 1))
        except Exception:
            p[k] = 1.0
    if float(p.get("weight") or 0) <= 0:
        p["weight"] = 0.01
    for prop in p.get("skuPropertyList") or []:
        if prop.get("attrName") in attr_map:
            prop["attrName"] = attr_map[prop["attrName"]]
        for a in prop.get("attrValueList") or []:
            if a.get("attrValue") in sku_map:
                a["attrValue"] = sku_map[a["attrValue"]]
            if a.get("imgUrl") in mapping:
                a["imgUrl"] = mapping[a["imgUrl"]]
    if p.get("imgUrls"):
        p["imgUrls"] = [mapping.get(u, u) for u in p["imgUrls"]]
    notes = p.get("notes") or ""
    notes = re.sub(r'src="([^"]+)"',
                   lambda m: 'src="%s"' % mapping.get(m.group(1), m.group(1)), notes)
    p["notes"] = notes
    return p


def save(detail_id, oss_md5, payload, site="MY"):
    f = WORK / f"save_{detail_id}.json"
    f.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([PY, str(EDIT), "save", str(detail_id), "--mode", "site", "--site", site,
                        "--oss-md5", oss_md5, "--file", str(f)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(r.stdout[-1500:])
    if r.stderr:
        print("STDERR:", r.stderr[-800:])
    return "success" in r.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["prepare", "run"])
    ap.add_argument("detail_id")
    ap.add_argument("--title", default="")
    ap.add_argument("--sku", default="{}", help='JSON: {"旧":"新"}')
    ap.add_argument("--attr", default="{}", help='JSON: {"属性名旧":"新"}')
    ap.add_argument("--no-translate", action="store_true")
    a = ap.parse_args()
    title = a.title
    sku_map = json.loads(a.sku)
    attr_map = json.loads(a.attr)
    oss, info = load_detail(a.detail_id)
    urls = collect_images(info)
    print(f"原图 {len(urls)} 张：主图{len(info.get('imgUrls') or [])}")
    mapping = {}
    if not a.no_translate:
        mapping, failed = translate(urls)
        print(f"翻译完成 {len(mapping)}/{len(urls)}，失败 {len(failed)}")
        if failed:
            for u in failed:
                print("  FAIL", u)
    payload = build_payload(info, title, sku_map, mapping, attr_map)
    if a.action == "prepare":
        f = WORK / f"payload_preview_{a.detail_id}.json"
        f.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print("预览:", f)
        print("title:", payload["title"])
        for prop in payload["skuPropertyList"]:
            print(" ", prop["attrName"], "->", [x["attrValue"] for x in prop["attrValueList"]])
        print("imgUrls[0]:", payload["imgUrls"][0][:100])
    else:
        ok = save(a.detail_id, oss, payload)
        print("保存结果:", "成功" if ok else "失败")


if __name__ == "__main__":
    main()
