# 马来西亚 TikTok Shop 精铺上品技能

将 1688 货源整理为马来西亚站妙手草稿。支持逐规格报价、马来语图文准备、发布前核对和发布状态追踪。每步用中文汇报。只发链接默认准备草稿，正式提交需明确授权。

## 安装

使用有私有仓库访问权的 GitHub 账号，在已登录 GitHub CLI 的终端运行以下命令。若目标目录已有本地技能，请先克隆到其他目录比较差异，保留已有配置。

```sh
gh repo clone MDwenhao/tiktok-my-auto "$HOME/.codex/skills/tiktok-my-auto"
```

在新的 Codex 会话中调用 `$tiktok-my-auto`，附上 1688 商品链接和折扣要求。多店时说明目标店铺。Windows 也可把仓库放在用户目录下的 .codex/skills/tiktok-my-auto。

### 安装配套技能（Windows）

将仓库放入 Codex 技能目录后，从仓库根目录运行以下 PowerShell 命令。已有同名技能时会保留，请比较版本后再决定是否更新。

```powershell
$skills = Join-Path $env:USERPROFILE '.codex/skills'
Get-ChildItem -LiteralPath './dependencies' -Directory | ForEach-Object {
    $target = Join-Path $skills $_.Name
    if (Test-Path -LiteralPath $target) {
        Write-Output "已存在，保留：$target"
    } else {
        Copy-Item -LiteralPath $_.FullName -Destination $target -Recurse
    }
}
```

四个配套技能应与 `tiktok-my-auto` 同级。使用自定义技能目录时，将命令中的 `$skills` 改为实际目录。安装完成后在新的 Codex 会话中调用主技能。

## 直接使用

- 只算价「这个链接按八折分规格算价，缺包装资料就列出来，不改店铺。」
- 准备草稿「这款先查重再采集，先看目标成交价，再问我打几折。图片翻译不用妙手付费额度。」
- 续查「按货源编号查询发布记录，超时不要重复提交。」

## 离线报价

在仓库根目录运行，使用 Python 3 标准库。演示汇率、佣金、运费和重量仅用于验证。八折传入 20。实重 211 克应使用 220 克报价档。缺少包装来源时暂停对应规格并返回非零退出码。

```sh
python3 scripts/batch.py < example.json
```

默认单件换单 ¥2、售后预留 5%、目标毛利率 40%。批量脚本默认工厂包邮。厂家另收快递费时需单独核实，使用 scripts/my_quote.py 的 --extra_cny 参数。详见 [报价口径](references/my-quote.md)。费用参数为静态快照，正式报价前复核平台规则、类目、汇率与实际结算。

## 联网依赖

仓库的 [dependencies](dependencies/) 包含妙手运营、TikTok 编辑、TikTok 发布和 playbook-seven 的 `sop-ecom-toolkit`。妙手技能来自运营 Skill 包 v1.0，`sop-ecom-toolkit` 来自 playbook-seven 提交 `cec98a9`，保留原许可证。店铺操作仍需连接本人授权的妙手 MCP，或使用已登录的妙手网页。图片处理需要对应工具。请在自己的客户端配置密钥。

近 30 天竞品商品卡占比、自然搜索订单和视频底部搜索词尚未接入自动采集。

## 让其他 AI 接手

把本仓库交给可读取文件的 AI，先读 [AGENTS.md](AGENTS.md)，再读 [SKILL.md](SKILL.md)。只有对话能力时可上传文档和示例，实际店铺操作仍需有权限的工具。其他客户端不会自动继承原机器的登录状态。

- [操作手册](docs/manual.md)
- [75 个场景与 5 套组合玩法](docs/scenarios.md)
- [近30天商品卡和自然搜索选品规则](docs/research.md)
- [历史榜单样本](data/my-home-20261114-20261213.csv)
