# 部门：发布上架部

## 职责
类目推荐、发布前编辑、把采集箱商品发布到 TikTok 店铺。目标：让商品从采集箱变成店铺在线商品。

## 引擎分工
全程 **API**——妙手开放了完整的采集箱→发布链路。

## API 调用
1. **类目推荐**（可选）：`miaoshou-erp-tiktok-category-recommend/scripts/tiktok_category_match.py match --detail-id <id> --site MY --shop-ids <你的shopId> ...`
   - ⚠️ AI 匹配需配 LLM endpoint/key（配置里暂空）；纯查类目树/属性可用。
2. **发布前编辑**：`miaoshou-erp-tiktok-product-edit/scripts/tiktok_collectbox.py`
   - `list --status not_published` 查待发布
   - `detail --detail-id <id> --mode site --site MY --shop-ids <你的shopId>` 看详情
   - `save --detail-id <id> ...` 改字段
   - 参数注意：分页是 `--page-size`（不是 `--size`）；status 三选一 not_published/timing_publish/published
3. **提交发布**：`miaoshou-erp-tiktok-product-publish/scripts/tiktok_publish.py`
   - `shops` 查店铺、`list-products` 看待发布、`publish --detail-ids <id> --shop-ids <你的shopId>` 提交

## 用户的店
- TikTok 马来跨境店：`shopId=<你的shopId>`（platform=tiktok, site=MY, CB=Y）
- 授权到期：2026-11-26 14:18（到期需去妙手重新授权）

## 卡点（用户明确规则 2026-11-19）
- **只有"发布到 TikTok"这一个动作需要停下确认**，其它动作（采集/认领/定价/编辑标题SKU/图片）一律自动执行，不要再逐个问用户确认——用户嫌烦。
- 发布前确认时，必须把**每个待发布产品逐条列清楚**：①1688 采购价 ②头程运费 ③产品名称/标题 ④售价（定价模板算出的）⑤目标店铺。让用户一次性 review 后确认。
- 发布后提醒用户去 TikTok 卖家后台核对上架状态（妙手 API 查不到在线产品）。

## 部门状态
- ✅ 全链路可用（实测 shops/list-products 正常，无权限报错）

## 🔴 发布前必查：详情描述里有没有中文（2026-11-22 踩坑）

**症状**：`publish` 接口返回 `✅ 发布成功`，等 75 秒后商品仍在 notPublished，`reason` 为 null，诊断工具显示 `结论: 可发布`。单独重发仍然"成功"但不入平台。**完全静默，没有任何错误提示。**

**真因**：`notes`（详情描述）里有中文文字。TikTok MY 站不接受含中文的描述。
实测：两个失败商品的 notes 分别含 54 和 692 个中文字符，内容都是 1688 批发商话术：
- "各位代销的小伙伴，此款产品有控价哦~~~淘宝控价15.9元，PDD控价15.8元…"
- "快递费用问题：亲，大客户快递费：100支以内快递费8元…"

同批成功的 28 个商品，notes 里**中文字符数全部为 0**（纯图文）。

**修复**：提取 notes 里所有 `<img>` 标签重建，丢掉文字：
```python
imgs = re.findall(r'<img[^>]*>', notes, flags=re.I)
new_notes = ''.join(f'<p>{t}</p>' for t in imgs[:12])
```
清完重新 save → 重新 publish → 一次通过。

**发布前检查清单（按顺序）**：
1. `notes` 里中文字符数必须为 0（`len(re.findall(r'[\u4e00-\u9fa5]', 纯文本))`）
2. `title` 必须已是目标语言
3. SKU 属性值必须已是目标语言
4. 品牌字段（shopList[].brandId）不能为空，无品牌填 "0"/"无品牌"
5. 图片数 ≤ 15、变体数 ≤ 100
6. 提交后**必须等 75~90 秒**回查 status，接口返回的 ✅ 只代表任务提交
