# 部门：店铺与商品部

## 职责
查授权店铺 / shopId、查已上架在线产品 / 销售数据。

## 引擎分工
| 目标 | 引擎 | 说明 |
|---|---|---|
| 授权店铺列表 / shopId | **API** | shop-query 技能，已实测 |
| 已上架在线产品 / 销售数据 | **CDP** | API 未开放（客服确认），只能网页看 |

## API 调用（店铺）
```bash
cd "%USERPROFILE%/.workbuddy/skills/miaoshou-erp-tools/sub-skills/shop-query"
# 查某站点（site 必填，不能空）
python scripts/shop_list.py list --platform tiktok --site MY
python scripts/shop_list.py list --platform shopee --site BR
python scripts/shop_list.py list --platform mercadolibre --site CBT
# 跨平台广查
python scripts/shop_list.py list-all
```
平台代码：tiktok / tiktokGlobal / shopee / shopeeGlobal / ozon / pddkj / pddkjChoice / mercadolibre。
TikTok 跨境店要同时查 `tiktok+MY` 和 `tiktokGlobal+TIKTOKGLOBAL`（同一店两条视图）。

## CDP 调用（在线产品）✅ 已跑通
入口：产品 → 在线产品 → **店铺产品**，URL `https://erp.91miaoshou.com/tiktok/item/item`。

抓取要点（虚拟表格）：
1. CDP attach → tab-select 到妙手标签（index 会变，用 tab-list 按标题"妙手-店铺产品"确认）。
2. 抓行：`document.querySelectorAll('.jx-pro-virtual-table__row')`。
3. **关键**：默认只渲染可视区 7 行，必须 `mousemove` 到表格区 + `mousewheel 0 800` 向下滚动，才会渲染全部行（否则漏数据）。
4. 每行字段：`.item-title`=标题；`.jx-pro-virtual-table__row-cell` 数组里正则取产品ID/货源ID/MYR价/CNY价/重量kg/创建时间。
5. 状态标签可切换：在售中/已下架/暂停销售/草稿/已删除，抓不同状态要先点对应标签。
6. 数量以页面当前显示为准——数据会动态重新同步（实测从 21 变 9）。

**重要**：API 查不到在线产品，别拿采集箱的 `published` 状态冒充——那是采集箱记录，不是店铺在线商品。用户雷区是数据不准。

## 部门状态
- ✅ 店铺查询：可用
- ❌ 在线产品 API：妙手未开放，仅 CDP
- ✅ 在线产品 CDP 路标：已跑通（2026-11-19）
