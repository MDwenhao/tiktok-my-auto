# 部门：内容优化部

## 职责
改商品标题/描述/文案、处理图片（去水印/白底/抠图/翻译）、把中文图改英文图。**双引擎接力最典型的部门。**

## 引擎分工（核心）
| 字段 | 引擎 | 说明 |
|---|---|---|
| 标题、描述、SKU 规格、关键词 | **API** | 文本字段，采集箱可读写 |
| 商品图片（改图/换图/翻译图片文字） | **CDP 网页** | API 无图片修改权限（客服确认） |
| 图片素材处理（去水印/白底/翻译） | **图片工具脚本** | 本地/URL 图片处理，产出新图 |

## API 调用（文本部分）
- 读商品：`miaoshou-erp-tiktok-product-edit/scripts/tiktok_collectbox.py detail --detail-id <id> ...`
- 改文本：同脚本 `save --detail-id <id> --payload <json>`
- AI 文案：`miaoshou-erp-tools/sub-skills/ai-product-polish/`（⚠️ 需 Cookie，尚未配通——用户给 Cookie 才能用）

## 图片换图（2026-11-20 打通，默认方案：**免费图床 + API 回写**）

用户规则：**妙手自带的图片翻译/AI生成/AI优化都要钱，默认禁用**（见 SKILL.md 铁律 6）。换图默认走下面这条零成本链路：

**1) 本地出图**（任选，不花妙手额度）
- AI 重绘去掉中文/换外语：用 ImageGen 带原图做 image-to-image，提示词强调"保持版式/产品/配色不变，只把中文换成目标语言，不要新增文字"
- 纯裁剪/去水印/白底：`miaoshou-erp-tools/sub-skills/image-processing/` 本地脚本
- ⚠️ ImageGen 出的图右下角有"AI生成"水印，用 PIL 裁掉底部约 4.5%：`im.crop((0,0,w,int(h*0.955)))`

**2) 上传到妙手自己的图床（免费、无需付费额度）**
```bash
# 打开图片空间（已登录态直接 tab-new）
node scripts/cdp.mjs "picture/index" eval probe.js        # 确认页面上有 input[type=file]
node scripts/cdp.mjs "picture/index" setfiles "input[type=file]" "D:/abs/a.jpg" "D:/abs/b.jpg" --wait=15000
```
- 路标：`https://erp.91miaoshou.com/picture/index`（妙手-图片管理）
- 上传后的地址形如 `https://earth-rt.chengji-inc.com/picture/<accountId>/<日期>/<uuid>.jpeg`，**这就是可用的公网 URL**
- 拿 URL：`node scripts/cdp.mjs "picture/index" eval piclist.js`（取页面上 `img.src`，按上传时间倒序）
- 顺序不保证等于上传顺序，批量换图前用 aHash 逐一比对确认映射（见 `scripts/replace_images.py` 里的思路）

**3) API 回写 imgUrls（替换原图）**
```bash
python scripts/replace_images.py     # 读详情 → 改 imgUrls → save → 回读验证
```
- `save` 的 payload 里 `imgUrls` / `notes`(HTML 内 `<img src>`) / `skuPropertyList[].attrValueList[].imgUrl` 都能改成任意 URL
- "删原图" = 从 `imgUrls` 数组里移除原图 URL；"放新图" = 把新 URL 插到数组第 0 位（主图位）
- 2026-11-20 实测：3 个美妆商品主图全部换成马来语版并回读一致

**4) 妙手自带图片翻译（有额度才用，默认跳过）**
接口能用但按张扣费：`--platform aeAi --source-lang zh --target-lang ms`，返回 `earth-rt.../temp_dir` 临时地址。额度只剩个位数时**别试**（无字图也扣）。

## 文本改马来语/外语（已跑通，推荐用 API）
网页"一键翻译"按钮实测点了不生效（标题 input 不变），**别依赖它**。改用 API 可靠：
```bash
# 1. 读完整JSON + ossMd5
python scripts/tiktok_collectbox.py detail <平台detailId> --mode site --site MY --raw
# 2. 改 JSON 里的 siteCollectItemInfo.title 和 skuPropertyList[].attrValueList[].attrValue（SKU名在这，不在skuMap）
# 3. payload 文件直接写 siteCollectItemInfo 内容本身（不要嵌套！脚本自己包装成body）
python scripts/tiktok_collectbox.py save <id> --mode site --site MY --oss-md5 <上一步的md5> --file payload.json
```
注意：save 会返回新 ossMd5，下次编辑要用新的；SKU 的 weight 等字段必须保留（api-spec 要求 >0）。

## 部门状态
- ✅ 文本读写（含改外语）：API 可用，3 个商品标题+SKU+属性名改马来语已实测（含 attrName：颜色→Warna、净含量→Isi Kandungan）
- ✅ 图片处理脚本：可用（去水印/白底/抠图）
- ✅ 换图全链路（2026-11-20 打通）：ImageGen 重绘 → 图片空间上传（CDP setfiles，免费）→ API 改 imgUrls → 回读验证。3 个美妆商品主图已换成马来语版
- ⚠️ 妙手图片翻译：能用但**按张扣费**，默认禁用（额度只剩个位数）
- ⚠️ AI 文案：需用户给 Cookie

## 保存必踩的两个坑（2026-11-20）
1. `packageLength/Width/Height` 平台校验 **不得小于 1**（1688 常有 0.5/0.1），小于 1 直接报 `siteCollectItemInfo.packageLength 不能小于1`；要 clamp 到 ≥1，否则整个保存失败。
2. `weight` 必须 > 0；每个 SKU 的 weight 也要有值。
3. payload 必须用**完整 siteCollectItemInfo**（读出来复制再改），只传改动字段会覆盖丢数据。

## 三条平台硬限制（2026-11-22 实测撞出来的）

| 限制 | 报错原文 | 处理 |
|---|---|---|
| **图片最多 15 张** | `siteCollectItemInfo.imgUrls 数组元素个数不能超过15个` | save 前先 `imgUrls[:15]`，保留主图 + 前 14 张 |
| **变体最多 100 个** | 超过会被截断或拒 | 上架前先算 `颜色数 × 规格数`，超了要砍维度 |
| **重量/尺寸 ≥ 1** | `packageLength 不能小于1` | clamp 到 ≥1（长宽高都是 cm） |

采集来的商品**不会自动受这些限制约束**（采集时直接入库），但只要一经 `save` 就会触发校验 —— 所以第一次保存 27 张图的商品会直接失败。

## 选品时的封面筛选（用户明确 2026-11-22）
见 `departments/sourcing.md`：排除工厂实景/厂房/生产线封面。
实测特征：**蓝色厂房外景 + 顶部一条 "Shantou Harmophone Cosmetics Co.,Ltd" 横幅**，56 个候选里抓出 18 个。
