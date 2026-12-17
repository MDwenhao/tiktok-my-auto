# 部门：定价利润部

## 职责
商品定价、算利润、盈亏平衡、用妙手定价模板。

## 引擎
**API**（定价模板接口实测开放） + 本地计算脚本。

## API 调用
```bash
cd "%USERPROFILE%/.workbuddy/skills/miaoshou-tiktok-ops/sub-skills/profit-operations"
python scripts/tiktok_pricing_api.py doctor
python scripts/tiktok_pricing_api.py templates --site MY           # 查该站点定价模板
python scripts/tiktok_pricing_api.py site-defaults --site MY       # 站点默认费率
```
计算（本地，不发请求）：
```bash
python scripts/calculate_tiktok_operations.py pricing-context --input <json> ...
python scripts/calculate_tiktok_operations.py price --input <json> ...   # 反推建议售价
python scripts/calculate_tiktok_operations.py unit --input <json> ...    # 评估已知价格
```

## 已知：MY 站 3 个定价模板
| ID | 名称 | 平台费 | 支付费 | 提现费 | otherCharge |
|---|---|---|---|---|---|
| 1996740 | 马来tk免佣金+代发费用 | 0% | 3.78% | 1% | 5 |
| 1961128 | 马来tk免佣金 | 0% | 3.78% | 1% | 2.5 |
| 1961123 | 马来TK 不免佣金 | 15.2% | 3.78% | 0% | 2.5 |

共同：币种 CNY、利润率 20%（bySalePriceProfit）、折扣 6、物流官方运费模板、买家运费 16.38。

## 坑
- `buyerLogisticCharge`（16.38）是**买家付的运费、算收入抵扣，不是卖家成本**。
- `otherCharge=5` 比普通版高 2.5，疑为代发费（推断非官方定义）。
- 用户提供商品成本 + 重量，才能算建议售价。

## 🔴 定价前必做：重量校验（2026-11-21 固化为硬步骤）

```bash
python %USERPROFILE%/.workbuddy/skills/miaoshou-ops/scripts/scan_weight.py [--site MY]
```

**为什么**：1688 采集过来的重量经常是错/空的。定价模板按重量算运费，重量错 → 售价错 → 每单亏钱。
实测一次扫描 76 条未发布，抓出 7 个错误（1 克的加绒帽、1000g 的 7 色眼影盘、10g 的模特道具、重量为空的眼线笔），而且**这些商品都已经按错值定过价了**。

**正确顺序（不可颠倒）**：
1. `scan_weight.py` 扫一遍，把 ❌ 和 ⚠️ 修掉（save 改 `weight`，**每个 SKU 的 weight 也要同步**）
2. 再跑定价（勾选 → 设置售价 → 选模板 → 应用）
3. 最后改标题 / SKU / 图片

**为什么不能颠倒**：定价模板只在点「应用」那一刻读一次重量，把结果写死进售价。之后再改重量，价格**不会**跟着变。所以要重跑一遍定价才会生效。

**合理重量参考**（脚本内置规则）：
| 品类 | 合理区间 |
|---|---|
| 发笔 / 眉笔 / 粉饼 / 口红 / 眼线 | 10~150g |
| 眼影盘 | 20~300g |
| 染发膏 / 染剂 | 80~300g |
| 小包装泡泡染 | 30~80g |
| 帽子 / 围巾 / 手套 | 50~600g |
| 保温杯 | 200~1200g |
| 模特道具 / 人台 | 500~8000g |

## 🔴 定价结果回读：用对字段（2026-11-22 踩坑）

采集箱列表接口 `searchCollectBoxDetail` 返回的价格字段含义（实测）：
- `sitePriceMap.MY` / `siteMinSkuPriceMap.MY` = **应用模板后的售价**（MYR）
- `siteAndMinSkuPriceIncludeVatMap.MY` = 含税售价
- `price` / `minSkuPrice` = 采购价（CNY，不是售价）
- 判断模板是否生效：`siteAndMinSkuPriceIncludeVatMap.MY` 应 > `sitePriceMap.MY`（含税>不含税）。若两者相等且 ≈ 采购价换算值 → **模板没生效**。

**验证模板算价的金标准：模板页「试算」**
- 入口：产品 → 快速上货 → 定价模板 → 目标模板行「试算」（URL `/tiktok/move_collect/price_template`）
- 弹窗填「产品采购价」「产品包裹重量」→「计算」，出税前售价原价/折后、本地展示价、详细费用拆分
- 试算的「税前售价(原价)」≈ 应用模板后 `sitePriceMap.MY`（实测眼影盘：试算19.31 vs 回读19.36 ✓）
- 模板真实参数（网页试算弹窗，比 API 更全）：利润率20%、折扣6折、平台佣金0%、交易手续费3.78%、增值税10%、提现1%、BCP0%、平台支持费0.82CNY、尾程运费服务税6%、其他费用(固定费)5CNY、尾程运费16.38(买家付)、头程=官方跨境物流小包、重量取值=spu

**🔴 误判教训：1.23 是"应用前旧快照"，不是模板算崩（2026-11-22 用户实测纠正）**
- 我曾把染眉膏 3540971496 回读的 1.23 误判为"模板没生效"，还怀疑重量读取异常——**全错**。
- 真实根因（已实测钉死）：自动化脚本 `tmp/pick.mjs` 勾选用的 kw 写错——染眉膏(3540971496)正确货源ID是 `1097509913994`，我却填成 `1012210875152`，而这个号属于**润唇膏 3540971549**。实测扫描46条：kw=`1012210875152` 精确命中润唇膏、kw=`1097509913994` 精确命中染眉膏。程序严格匹配了我给错的ID → 勾上润唇膏 → 染眉膏没被选中 → 回读到旧值1.23 → 误判模板坏。不是"猜"，是"严格执行错误输入"。
- pick.mjs 匹配逻辑缺陷：`t = 整行 innerText; t.includes(kw)`（子串包含），不是对 `sourceItemId` 字段精确等值。即使 kw 填对也可能被行内其他数字误命中。**以后应选：① fetch 后 `x.sourceItemId === 目标ID` 字段级匹配；或 ② 走页面顶部「货源ID」搜索框过滤到唯一行再勾（用户手动路径，最稳）。**
- 用户手动按标准路径操作后（货源ID精确搜索 → 勾选 → 设置售价 → 使用定价模板 →「马来tk免佣金+代发费用」→ 应用）**完全成功**：`sitePriceMap.MY=13.40`、`含税展示价=14.90`，与试算 13.40 一模一样。模板没问题、商品没问题。
- **正确操作路径**：在采集箱顶部「货源ID」搜索框输入准确货源ID 精确定位 → 勾选 → 设置售价 → 用定价模板 → 应用。**不要**靠全列表翻页+标题/错误 kw 匹配勾选。
- **回读校验**：应用后 `sitePriceMap.MY` 应 ≈ 模板试算的税前售价；含税展示价 > 售价。若回读值 = 采购价换算（如 ¥2→1.23 MYR），先怀疑**读错字段/读到应用前快照/勾选错行**，重开标签重新精确搜索再应用，别急着判定模板坏了。

## 部门状态
- ✅ 模板查询 + 计算脚本可用
- ✅ 重量校验脚本可用（`scripts/scan_weight.py`）
- ✅ 模板试算验证法（2026-11-22）

