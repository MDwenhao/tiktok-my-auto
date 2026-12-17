import sys, json
sys.path.insert(0, '.')
from swap_product import load_detail, build_payload, save

BASE = "https://earth-rt.chengji-inc.com/picture/15038026/2026-11-20/"
NEW = {
    "3546812206": [BASE + "d40bc4ad-cf05-4a47-9238-e511d9d68c56.jpeg",
                   BASE + "f04767ef-ff43-4c5a-940d-579b7fc32a0a.jpeg"],
    "3546811762": [BASE + "c7955b29-31ac-441c-9709-a407cc2eac77.jpeg"],
    "3546811717": [BASE + "3655f8c0-1ad6-4f97-8eba-c77f20787423.jpeg"],
}

for did, urls in NEW.items():
    oss, info = load_detail(did)
    before = list(info['imgUrls'])
    print("###", did, "原图数", len(before))
    print("   原图1:", before[0][:80])
    payload = build_payload(info, '', {}, {}, {})
    pkg = [max(1.0, float(payload.get('packageLength') or 1)), max(1.0, float(payload.get('packageWidth') or 1)),
           max(1.0, float(payload.get('packageHeight') or 1))]
    payload['packageLength'], payload['packageWidth'], payload['packageHeight'] = pkg
    # 新图放最前，原有图保留在后面（原主图如果重复则去重）
    merged = [u for u in urls if u not in before] + before
    payload['imgUrls'] = merged
    ok = save(did, oss, payload)
    print("   save:", ok)
    oss2, info2 = load_detail(did)
    print("   现图数", len(info2['imgUrls']), "主图:", info2['imgUrls'][0][:70])
    print("   第2张:", info2['imgUrls'][1][:70] if len(info2['imgUrls']) > 1 else None)
