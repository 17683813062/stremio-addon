"""
静态插件本地预览服务器。

标准库实现，无需安装依赖。带 CORS 头（Stremio 客户端要求），
并且禁用了缓存，方便开发时立即看到改动。

用法:
    python tools/serve.py            # 默认 http://127.0.0.1:7001
    python tools/serve.py 8080       # 指定端口
"""
import functools
import http.server
import os
import socketserver
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        # Stremio 客户端从网页端调用插件时需要跨域支持
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        # 开发期禁用缓存
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("[static-addon] " + fmt % args + "\n")
        sys.stderr.flush()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 7001
    if not DIST.exists():
        print("dist 不存在，请先运行: python tools/build.py")
        sys.exit(1)

    handler = functools.partial(Handler, directory=str(DIST))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"静态插件服务已启动: http://127.0.0.1:{port}/manifest.json", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n已停止", flush=True)


if __name__ == "__main__":
    main()
