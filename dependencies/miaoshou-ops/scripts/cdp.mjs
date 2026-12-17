// 妙手 CDP 直连工具 v3（2026-11-20）
// 单次约 0.2s，绕开 playwright-cli 的"每条命令重连 + 重抓快照"开销
//
// 用法：
//   node cdp.mjs tabs                                            列出所有标签页
//   node cdp.mjs <tab关键字> eval <js文件> [--front]               执行 JS（可 async，返回 JSON）
//   node cdp.mjs <tab关键字> waitfor <css> [--timeout=15000]       等元素出现
//   node cdp.mjs <tab关键字> clicktext "<文字>" [--wait=2000]      真实鼠标点文字按钮
//   node cdp.mjs <tab关键字> click "<css>" [--wait=2000]           真实鼠标点元素
//   node cdp.mjs <tab关键字> type "<css>" "<文本>"                  真实输入（触发 v-model）
//   node cdp.mjs <tab关键字> shot <输出png>                        截图
//   node cdp.mjs <tab关键字> setfiles <css> <文件...> [--wait=8000] 给 file input 塞本地文件
//   node cdp.mjs <tab关键字> front                                 切到前台
//
// 自动容错：命令 5 秒无响应（Chrome 冻结后台标签）→ 自动激活该标签并重试一次
import fs from 'fs';

const args = process.argv.slice(2);
const tabKw = args[0];
const mode = args[1];
const CDP = process.env.MIAOSHOU_CDP_HTTP || 'http://127.0.0.1:9222';

const list = await (await fetch(CDP + '/json/list')).json();
const allPages = list.filter(t => t.type === 'page');

if (mode === 'tabs' || tabKw === 'tabs') {
  console.log(JSON.stringify(allPages.map((t, i) => ({ i, title: t.title, url: t.url, id: t.id })), null, 1));
  process.exit(0);
}

const pages = allPages.filter(t => !tabKw || t.url.includes(tabKw) || (t.title || '').includes(tabKw));
if (!pages.length) {
  console.log(JSON.stringify({ error: 'no-tab-matched', kw: tabKw, tabs: allPages.map(t => t.url) }, null, 1));
  process.exit(1);
}
const page = pages[0];
const ws = new WebSocket(page.webSocketDebuggerUrl);
let seq = 0;
const pending = new Map();

const send = (method, params = {}, ms = 8000) => new Promise((res, rej) => {
  const i = ++seq;
  const timer = setTimeout(() => { pending.delete(i); rej(new Error('cdp-timeout:' + method)); }, ms);
  pending.set(i, {
    res: v => { clearTimeout(timer); res(v); },
    rej: e => { clearTimeout(timer); rej(e); },
  });
  ws.send(JSON.stringify({ id: i, method, params }));
});

ws.onmessage = (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) {
    const p = pending.get(m.id);
    pending.delete(m.id);
    m.error ? p.rej(new Error(JSON.stringify(m.error))) : p.res(m.result);
  }
};
ws.onerror = () => {};

await new Promise((r, j) => {
  const t = setTimeout(() => j(new Error('ws-open-timeout')), 5000);
  ws.onopen = () => { clearTimeout(t); r(); };
});
process.on('exit', () => { try { ws.close(); } catch (e) {} });
process.on('SIGTERM', () => { try { ws.close(); } catch (e) {} process.exit(1); });

// 命中 Chrome 后台标签冻结时，激活标签后重试
async function wake() {
  try { await fetch(`${CDP}/json/activate/${page.id}`); } catch (e) {}
  await new Promise(r => setTimeout(r, 900));
}
async function tryEval(expression, ms = 5000) {
  const p = { expression, awaitPromise: true, returnByValue: true, allowUnsafeEvalBlockedByCSP: true };
  try {
    return await send('Runtime.evaluate', p, ms);
  } catch (e) {
    if (!String(e.message).includes('cdp-timeout')) throw e;
    await wake();
    return await send('Runtime.evaluate', { ...p, awaitPromise: true }, Math.max(ms, 12000));
  }
}

await send('Runtime.enable', {}, 4000).catch(() => {});
await send('DOM.enable', {}, 4000).catch(() => {});

const flag = (name, dflt) => {
  const a = process.argv.find(x => x.startsWith(`--${name}=`));
  return a ? Number(a.split('=')[1]) : dflt;
};
const out = (v) => console.log(JSON.stringify(v, null, 1));
const evalJs = async (code, ms = 5000) => {
  const r = await tryEval(code, ms);
  if (r && r.exceptionDetails) return { error: r.exceptionDetails.text, detail: r.exceptionDetails.exception?.description };
  return r && r.result ? r.result.value : r;
};

if (mode === 'eval') {
  if (process.argv.includes('--front')) await send('Page.bringToFront', {}, 4000).catch(() => {});
  out(await evalJs(fs.readFileSync(args[2], 'utf8'), flag('timeout', 5000)));
} else if (mode === 'front') {
  await send('Page.bringToFront', {}, 5000);
  out({ ok: true, url: page.url });
} else if (mode === 'waitfor') {
  const sel = args[2];
  const timeout = flag('timeout', 15000);
  const t0 = Date.now();
  let ok = false;
  const expr = `(()=>{const e=document.querySelector(${JSON.stringify(sel)});return !!(e&&e.getBoundingClientRect().height>0)})()`;
  while (Date.now() - t0 < timeout) {
    const v = await evalJs(expr).catch(() => false);
    if (v === true) { ok = true; break; }
    await new Promise(res => setTimeout(res, 200));
  }
  out({ selector: sel, ok, ms: Date.now() - t0 });
} else if (mode === 'clicktext' || mode === 'click') {
  // 真实鼠标事件（Input.dispatchMouseEvent），isTrusted=true，能驱动 Vue/Element 组件
  const key = args[2];
  const expr = mode === 'clicktext'
    ? `(()=>{const t=${JSON.stringify(key)};const cs=[...document.querySelectorAll('button,span,div,a,li,label')].filter(e=>e.children.length===0&&e.textContent.trim()===t&&e.getBoundingClientRect().height>0);if(!cs.length)return null;const e=cs[0];e.scrollIntoView({block:'center',inline:'center'});const b=e.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2,tag:e.tagName,cls:(e.className||'').toString().slice(0,40),n:cs.length};})()`
    : `(()=>{const e=document.querySelector(${JSON.stringify(key)});if(!e)return null;e.scrollIntoView({block:'center',inline:'center'});const b=e.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2,tag:e.tagName,cls:(e.className||'').toString().slice(0,40),n:1};})()`;
  const p = await evalJs(expr);
  if (!p) { out({ error: 'not-found', key, mode }); process.exit(1); }
  await new Promise(res => setTimeout(res, 150));
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: p.x, y: p.y, button: 'none' }, 4000);
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: p.x, y: p.y, button: 'left', clickCount: 1 }, 4000);
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: p.x, y: p.y, button: 'left', clickCount: 1 }, 4000);
  const waitMs = flag('wait', 0);
  if (waitMs) await new Promise(res => setTimeout(res, waitMs));
  out({ ok: true, mode, key, at: [Math.round(p.x), Math.round(p.y)], tag: p.tag, matches: p.n });
} else if (mode === 'type') {
  const key = args[2];
  const text = args[3] ?? '';
  const focused = await evalJs(`(()=>{const e=document.querySelector(${JSON.stringify(key)});if(!e)return null;e.focus();if(e.select)e.select();return e.tagName;})()`);
  if (!focused) { out({ error: 'not-found', key }); process.exit(1); }
  await send('Input.insertText', { text }, 5000);
  const waitMs = flag('wait', 300);
  await new Promise(res => setTimeout(res, waitMs));
  out({ ok: true, key, typed: text, value: await evalJs(`(()=>{const e=document.querySelector(${JSON.stringify(key)});return e?e.value:null})()`) });
} else if (mode === 'shot') {
  const res = await send('Page.captureScreenshot', { format: 'png' }, 15000);
  const buf = Buffer.from(res.data, 'base64');
  fs.writeFileSync(args[2], buf);
  out({ ok: true, path: args[2], bytes: buf.length });
} else if (mode === 'setfiles') {
  const selector = args[2];
  const rest = args.slice(3);
  const waitMs = flag('wait', 3000);
  const files = rest.filter(a => !a.startsWith('--')).map(f => f.replace(/^"|"$/g, ''));
  const r = await tryEval(`document.querySelector(${JSON.stringify(selector)})`).catch(() => null);
  if (!r || !r.result || !r.result.objectId) { out({ error: 'input-not-found', selector }); process.exit(1); }
  await send('DOM.setFileInputFiles', { objectId: r.result.objectId, files }, 10000);
  const t0 = Date.now();
  await new Promise(res => setTimeout(res, waitMs));
  out({ ok: true, selector, files, waitedMs: Date.now() - t0 });
} else {
  out({ error: 'bad-mode', mode, usage: 'tabs | eval | waitfor | clicktext | click | type | shot | setfiles | front' });
}
ws.close();
