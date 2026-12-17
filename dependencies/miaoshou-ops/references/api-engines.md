# API 引擎速查

## 是什么
妙手开放平台（JCOP）的 HTTP API，域名 `https://openapi-erp.91miaoshou.com`，POST + JSON，HmacSHA256 签名。

## 签名（已封装在各技能脚本里，不用手搓）
```
sign = HmacSHA256(appSecret, appSecret + path + timestamp + appKey + bodyJson + appSecret)
```
请求头：`x-app-key` / `x-timestamp`（秒级）/ `x-sign`（小写 hex）。密钥已落本地 config.json，禁止回显。

## 调用原则
- 结构化数据（文本、数字、列表、模板）**一律优先走 API**——快、稳、可批量。
- 调用前先看目标部门的细则文件，里面写了具体脚本路径和命令。
- 报错处理：`signInvalid` 查签名、`appNoPermission` 去妙手后台勾权限、`ipNotInWhitelist` 查白名单、`signExpired` 查本机时间。

## 官方技能脚本路径（base = %USERPROFILE%\.workbuddy\skills）
| 能力 | 脚本 |
|---|---|
| 查店铺 | `miaoshou-erp-tools/sub-skills/shop-query/scripts/shop_list.py` |
| 采集货源 | `miaoshou-erp-tools/sub-skills/source-import/scripts/source_import.py` |
| AI 文案 | `miaoshou-erp-tools/sub-skills/ai-product-polish/scripts/miaoshou_ai_polish.py`（需 Cookie，未配通） |
| 图片处理 | `miaoshou-erp-tools/sub-skills/image-processing/scripts/miaoshou_image_processing.py` |
| 公共采集箱 CRUD | `miaoshou-erp-common-collectbox-manage/scripts/collectbox_crud.py` |
| 认领 | `miaoshou-erp-product-claim/scripts/claim_to_platform.py` |
| 类目推荐 | `miaoshou-erp-tiktok-category-recommend/scripts/tiktok_category_match.py`（AI 匹配需配 LLM） |
| TikTok 采集箱编辑 | `miaoshou-erp-tiktok-product-edit/scripts/tiktok_collectbox.py` |
| TikTok 发布 | `miaoshou-erp-tiktok-product-publish/scripts/tiktok_publish.py` |
| 定价模板/利润计算 | `miaoshou-tiktok-ops/sub-skills/profit-operations/scripts/tiktok_pricing_api.py` + `calculate_tiktok_operations.py` |

## ⭐ 网页内部接口（开放平台查不到时用这条腿）
采集箱开放接口 `search_collect_box_detail_list` 返回 0，但网页有 106 个 → 用 **页面自带接口** 补位（2026-11-20 破解，已验证）：

```js
// 在已登录的采集箱页面里 eval，credentials:'include' 复用登录态
fetch('https://erp.91miaoshou.com/api/platform/tiktok/move/collect_box/searchCollectBoxDetail', {
  method:'POST', credentials:'include',
  headers:{'Content-Type':'application/x-www-form-urlencoded'},
  body:'claimPublishShopStatus=published&titleType=multi&remarkType=multi&status=notPublished&filterCidSite=MY&pageNo=1&pageSize=100'
})
```
返回 `{result,total,detailList[]}`，每条含：`collectBoxDetailId`(=开放平台 detailId)、`site`、`sourceItemId`(1688 ID)、`title`、`price`(采购价CNY)、`sitePriceMap`、`siteAndMinSkuPriceIncludeVatMap`(各站售价)、`weight`、`siteAndCatMap`(类目+英文面包屑)、`collectBoxDetailShopList`(店铺/仓库/售价)、`dataPath`。

**怎么找到任意页面的内部接口**：页面 eval 里 hook `XMLHttpRequest.prototype.open/send` 记录 URL+body → 点一次「搜索/查询」→ 读 hook 记录。比翻 JS bundle 快。
> 注意 `performance.getEntriesByType('resource')` 有 250 条上限，老请求会被挤掉，所以用 hook 而不是翻性能条目。

## 图片文字翻译（付费额度）
`POST /open/v1/product/common/translate/translate_image`
`{imageUrls:[], sourceLang:'zh', targetLang:'ms', translatePlatform:'aeAi'}` → `translateImageUrlResultList[].newImageUrl`
- `translatePlatform` 是引擎名 **aeAi / tosoiot / ykt**（查 `/open/v1/product/common/translate/get_support_language_config` 拿支持矩阵），不是平台名。
- 按张扣付费资源包额度；额度不足报 `额度不足，当次申请使用[n]，剩余额度[m]`。
- 返回的是 `earth-rt.chengji-inc.com/temp_dir/...` 临时链接，发布时平台会即时抓取，够用；长期存放需转存。

## 注意
- 每个 Bash 调用是独立进程，**密钥靠本地 config.json 读取**，不要靠环境变量跨调用传递。
- 只读验证命令：店铺 `list`、采集箱 `list`/`doctor`、发布 `shops`/`list-products`、定价 `templates`。
- `--output/-o` 是**全局参数**，必须写在子命令前面（`--output x.json detail <id>`），写后面会报 unrecognized arguments。
- 输出里"✅ 保存成功"并不包含英文 success，脚本判断成功要看中文或 `code`。
