"""妙手 ERP MCP 客户端：单连接复用 + 工具清单缓存。

密钥只从环境变量 MIAOSHOU_MCP_KEY 读取，绝不写入文件/日志。
用法（被 fast_listing.py 导入，或命令行自检）：
    MIAOSHOU_MCP_KEY=xxx python3 miaoshou_mcp.py --discover
"""
import http.client
import json
import os
import ssl
import time
from pathlib import Path
from urllib.parse import urlparse

CACHE_DIR = Path(os.environ.get("FAST_LISTING_CACHE", Path.home() / ".cache" / "tiktok-my-auto"))
DEFAULT_URL = os.environ.get("MIAOSHOU_MCP_URL", "https://j.erp.91miaoshou.com/mcp")


class MiaoshouMCP:
    """Streamable HTTP MCP，同一进程内复用一条 HTTPS 连接与 session。"""

    def __init__(self, url=DEFAULT_URL, key=None, timeout=30):
        self.url = urlparse(url)
        self.key = key or os.environ.get("MIAOSHOU_MCP_KEY", "")
        if not self.key:
            raise RuntimeError("缺 MIAOSHOU_MCP_KEY 环境变量（密钥不写文件，运行时注入）")
        self.timeout = timeout
        self._conn = None
        self._session_id = None
        self._seq = 0
        self._tools = None

    # --- 连接复用 -----------------------------------------------------
    def _connect(self):
        if self._conn is None:
            ctx = ssl.create_default_context()
            self._conn = http.client.HTTPSConnection(
                self.url.hostname, self.url.port or 443, timeout=self.timeout, context=ctx)
        return self._conn

    def _post(self, payload):
        body = json.dumps(payload, ensure_ascii=False).encode()
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "X-Mcp-Key": self.key,
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        for attempt in (1, 2):  # 连接被服务端回收时重连一次，业务不盲重试
            try:
                conn = self._connect()
                conn.request("POST", self.url.path or "/mcp", body, headers)
                resp = conn.getresponse()
                raw = resp.read()
                sid = resp.getheader("Mcp-Session-Id")
                if sid:
                    self._session_id = sid
                if resp.status >= 400:
                    raise RuntimeError(f"MCP HTTP {resp.status}: {raw[:300]!r}")
                return self._parse(raw, resp.getheader("Content-Type", ""))
            except (http.client.HTTPException, ConnectionError, ssl.SSLError):
                self._conn = None
                if attempt == 2:
                    raise

    @staticmethod
    def _parse(raw, content_type):
        text = raw.decode("utf-8", "replace").strip()
        if not text:
            return {}
        if "text/event-stream" in content_type or text.startswith("event:") or "\ndata:" in text:
            last = {}
            for line in text.splitlines():
                if line.startswith("data:"):
                    try:
                        last = json.loads(line[5:].strip())
                    except json.JSONDecodeError:
                        pass
            return last
        return json.loads(text)

    def _rpc(self, method, params=None):
        self._seq += 1
        out = self._post({"jsonrpc": "2.0", "id": self._seq, "method": method,
                          "params": params or {}})
        if "error" in out:
            raise RuntimeError(f"MCP {method} 错误: {out['error']}")
        return out.get("result", {})

    # --- 业务 ---------------------------------------------------------
    def initialize(self):
        result = self._rpc("initialize", {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "tiktok-my-auto-fast", "version": "1.0.0"},
        })
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return result

    def tools(self, max_age=86400):
        """工具清单缓存 24h：省掉每次上品的发现往返。"""
        if self._tools is not None:
            return self._tools
        cache = CACHE_DIR / "miaoshou-tools.json"
        if cache.exists() and time.time() - cache.stat().st_mtime < max_age:
            self._tools = json.loads(cache.read_text())
            return self._tools
        tools, cursor = [], None
        while True:
            params = {"cursor": cursor} if cursor else {}
            page = self._rpc("tools/list", params)
            tools += page.get("tools", [])
            cursor = page.get("nextCursor")
            if not cursor:
                break
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(tools, ensure_ascii=False))
        self._tools = tools
        return tools

    def find_tool(self, *keywords):
        """按关键词找工具名（妙手工具名以实时发现为准，不硬编码猜测）。"""
        for tool in self.tools():
            name = tool.get("name", "")
            if all(k.lower() in name.lower() for k in keywords):
                return name
        return None

    def call(self, name, arguments=None):
        result = self._rpc("tools/call", {"name": name, "arguments": arguments or {}})
        if result.get("isError"):
            raise RuntimeError(f"工具 {name} 返回错误: {str(result)[:400]}")
        return result


if __name__ == "__main__":
    import sys
    if "--discover" in sys.argv:
        t0 = time.time()
        client = MiaoshouMCP()
        info = client.initialize()
        print(f"连接+初始化 {time.time()-t0:.2f}s server={info.get('serverInfo')}")
        t0 = time.time()
        names = [t["name"] for t in client.tools(max_age=0)]
        print(f"工具发现 {time.time()-t0:.2f}s 共 {len(names)} 个（已缓存24h）")
        for n in names:
            print(" -", n)
    else:
        print(__doc__)
