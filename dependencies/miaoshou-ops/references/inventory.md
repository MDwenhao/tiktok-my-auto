# 技能清单（已整合的官方技能）

7 个已装妙手技能，按"部门"归属。本总 Skill 不复制它们的代码，只负责路由和编排——真正干活时调用下面的脚本。

## 部门 → 技能映射

| 部门 | 调用的技能 | 技能路径 | 状态 |
|---|---|---|---|
| 店铺与商品部 | miaoshou-erp-tools / shop-query | `miaoshou-erp-tools/sub-skills/shop-query/` | ✅ 密钥已配，实测可用 |
| 选品采集部 | miaoshou-erp-tools / source-import | `miaoshou-erp-tools/sub-skills/source-import/` | ✅ 密钥已配 |
| 选品采集部 | （CDP 市场搜款） | 走 CDP，无独立技能 | 🆕 待建细则 |
| 采集箱部 | common-collectbox-manage | `miaoshou-erp-common-collectbox-manage/` | ✅ 实测可用 |
| 采集箱部 | product-claim | `miaoshou-erp-product-claim/` | ✅ 实测可用 |
| 内容优化部 | miaoshou-erp-tools / ai-product-polish | `miaoshou-erp-tools/sub-skills/ai-product-polish/` | ⚠️ 需 Cookie，未配通 |
| 内容优化部 | miaoshou-erp-tools / image-processing | `miaoshou-erp-tools/sub-skills/image-processing/` | ✅ 密钥已配，支持图片翻译 |
| 内容优化部 | （CDP 改图回写） | 走 CDP，无独立技能 | 🆕 待建细则 |
| 定价利润部 | profit-operations | `miaoshou-tiktok-ops/sub-skills/profit-operations/` | ✅ 实测可用，MY 3 模板 |
| 发布上架部 | tiktok-category-recommend | `miaoshou-erp-tiktok-category-recommend/` | ⚠️ 基础可用，AI 匹配需配 LLM |
| 发布上架部 | tiktok-product-edit | `miaoshou-erp-tiktok-product-edit/` | ✅ 实测可用 |
| 发布上架部 | tiktok-product-publish | `miaoshou-erp-tiktok-product-publish/` | ✅ 实测可用 |
| 增长策略部 | tiktok-ops（5 个子技能） | `miaoshou-tiktok-ops/sub-skills/` | ✅ 策略知识，不碰数据 |

## 未安装 / 不可用
- 订单查询、物流查询：无对应技能，走 CDP 网页。
- TK 在线产品管理接口：妙手未开放（客服确认），只能 CDP 网页操作。
- 自动选品数据：策略技能靠用户提供数据，无抓取脚本。

## 维护规则
- 装了新技能 → 更新本表 + 对应部门细则。
- 某技能配通了新鉴权（如 AI 文案的 Cookie、类目的 LLM）→ 把状态从 ⚠️ 改成 ✅。
