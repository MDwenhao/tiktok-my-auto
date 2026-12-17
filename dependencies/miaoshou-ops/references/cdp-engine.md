# CDP 引擎速查

## ⭐ 首选：`scripts/cdp.mjs`（直连 WebSocket，0.2 秒/次）

2026-11-20 新增，**默认用这个**。用 Node 22 内置 WebSocket 直接连 Chrome，不经 playwright-cli，单次调用约 0.19 秒（playwright-cli 要 5~15 秒，用户明确抱怨过慢）。

```bash
# 1) 执行任意 JS（返回 JSON）
cd <你的工作目录>/tmp && node "%USERPROFILE%/.workbuddy/skills/miaoshou-ops/scripts/cdp.mjs" "采集箱" eval probe.js

# 2) 给 file input 塞本地文件（图片上传/Excel导入，不需要弹系统文件框）
node "%USERPROFILE%/.workbuddy/skills/miaoshou-ops/scripts/cdp.mjs" "picture/index" setfiles "input[type=file]" \
  "D:/abs/a.jpg" "D:/abs/b.jpg" --wait=15000
```

- 第 1 个参数是**标签页关键字**（匹配 url 或 title 子串，如 `picture/index`、`采集箱`、`item/item`）
- `eval` 模式：JS 文件里写表达式/IIFE，`awaitPromise:true`，返回值自动 JSON 化
- `setfiles` 模式：自动 `DOM.setFileInputFiles` 并等待 `--wait` 毫秒让页面上传完成
- 一次 Bash 命令可以连跑多条 `node cdp.mjs ...`，每条 0.2s，适合串联多步

**v3 新增（2026-11-20）：真实鼠标与键盘**
```bash
node cdp.mjs "<tab>" clicktext "重置"                 # 按可见文字点（真实 mousemove/press/release）
node cdp.mjs "<tab>" click ".jx-dialog__headerbtn"    # 按 CSS 选择器点
node cdp.mjs "<tab>" type "input[placeholder*=搜索]" "苗染"   # 真实输入，能驱动 Vue v-model
```
- `clicktext` / `click` 用的是 `Input.dispatchMouseEvent`，事件 `isTrusted=true`，Vue/Element 组件会正常响应（`el.click()` 合成事件有时不认）
- `type` 用 `Input.insertText`，触发原生 `beforeinput/input`，比"改 value + dispatchEvent"更贴近真手
- 实测：`clicktext` 约 1.0s（含 `--wait`），`eval` 0.17s

## ⚠️ Chrome 会冻结后台标签页 → CDP 命令直接无响应（v3 已自动处理）
实测：22 个标签页里有 7 个 `Runtime.evaluate` 连 `1+1` 都不返回（超时），全是长时间在后台的页面（Chrome Memory Saver 冻结了渲染进程）。
- 症状：脚本不报错、不返回，**一直挂着**（看起来像"卡死"）
- 解法：`curl http://127.0.0.1:9222/json/activate/<targetId>` 激活标签，之后立即恢复
- v3 已内置：任何命令 5 秒无响应 → 自动激活该标签 → 重试一次（实测从"永久挂死"变成 14 秒内自愈）
- 也可以主动 `node cdp.mjs "<tab>" front` 先切前台

## ⚠️ 后台标签页定时器节流（实测 64 秒 vs 8 秒）
Chrome 会把**后台标签页**的 `setTimeout`/`setInterval` 节流到约 1 次/分钟。实测在后台标签里跑 `await sleep(8000)` 的脚本，实际耗时 **64 秒**。
→ 脚本里需要"等待页面反应"时：① 用 `waitfor`（轮询在 Node 侧，不受节流）；② 或加 `--front` 把标签切前台；③ 超长等待用 bash `sleep` 分段，别写在页面 JS 里。

## 是什么
通过 Chrome DevTools Protocol 接管**用户本机已登录的 Chrome**，操作妙手网页后台——用来做 API 做不到的动作（改图片、操作在线产品、市场页搜款）。

## 环境（2026-11-19 实测）
- 本机 Chrome 147 正带调试端口运行：`http://127.0.0.1:9222`
- 已登录：妙手 ERP、马帮、1688、TikTok Shop 等

## L3 备选：playwright-cli —— 什么情况下才真的需要它

**不是禁用，是"只在 cdp.mjs 做不到时用"**。判断标准是能力，不是顺手。

| 场景 | 为什么 cdp.mjs 不行 | 用 playwright-cli |
|---|---|---|
| 跨域 iframe 里的元素 | 只操作主 frame，进不了子 frame | `frameLocator` 或 snapshot 里带 frame 前缀的 ref |
| 拖拽排序 / 拖拽上传 | 需要连续 mousemove 轨迹与中间态 | `dragTo` / 手动 mouse.down-move-up |
| 富文本编辑器（contenteditable） | 直接设 innerHTML 不触发编辑器内部状态 | `fill` / `type` 逐字输入 |
| hover 才出现的菜单 | 合成 mouseenter 不一定触发 | `hover()` 真实指针 |
| Shadow DOM / 复杂定位 | `document.querySelector` 穿不透 | Playwright 选择器引擎能穿透 |
| 需要等网络空闲 / 元素可点击 | 得自己写轮询 | 自带 auto-wait |
| 多窗口、新标签页、下载拦截 | 需自己管理 target | 原生支持 |

使用方法（**必须一条命令跑完整流程**）：
```bash
P="npx @playwright/cli@0.1.24 -s=ops"
$P attach --cdp http://127.0.0.1:9222 >/dev/null 2>&1 && \
$P tab-list | grep "关键词" && \
$P tab-select <索引> && \
$P <操作> && $P eval "() => 回读结果"
```
⚠️ session 每条 Bash 命令结束即失效，跨命令会丢上下文；`upload` 需要挂起的 file chooser，跨命令会报错 → 传文件一律用 `cdp.mjs setfiles`。

## 踩坑记录
- `offsetParent` 判断弹窗可见性**不可靠**（`position:fixed` 元素返回 null），改用 `getBoundingClientRect().height/width > 0`。
- 妙手「批量编辑」弹窗左侧商品列表点击后**右侧图片区不跟随切换**，不能用它做单商品改图；单商品改图走 API `save` 改 `imgUrls`。
- 收藏夹/列表是虚拟滚动，只渲染可视 8 行，需要滚动才会加载更多。

## 常用命令
| 命令 | 用途 |
|---|---|
| `attach --cdp http://127.0.0.1:9222` | 接管 Chrome（每条命令第一步） |
| `tab-list` / `tab-new [url]` / `tab-select <i>` | 标签页管理 |
| `snapshot` | 抓页面结构，**用来现场找按钮，不靠死记坐标** |
| `find <text>` | 在快照里搜文字定位元素 |
| `click <target>` / `fill <target> <text>` | 点击、填表 |
| `eval "() => ..."` | 读 DOM 内容（只读优先） |
| `screenshot` | 截图确认状态 |
| `requests` / `request <i>` | **抓网页发出的网络请求——逆向网页调用的 API，找接口路径的利器** |

## 找入口的方法（路标不全时）
1. `tab-new` 打开妙手后台首页，用 `snapshot` 看左侧菜单。
2. 按用户说的目标关键词（如"在线产品""找货市场"）用 `find` 在快照里搜。
3. 找到菜单 → `click` → `snapshot` 看新页面 → 循环，直到定位目标。
4. 走通后**必须**把菜单路径追加到 `roadmap.md`。

## 安全
- 只读探索随便做；写操作（发布、改图、删除）前必须停下来等用户确认。
- 不碰用户的其它标签页（马帮、1688 等）除非任务明确需要。
- 用完不 `tab-close` 用户原有的标签页。
