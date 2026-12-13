"""
静态插件构建脚本。

作用：把 src/ 下的模板 JSON 渲染成 dist/ 下可直接部署的静态文件。

关键设计
--------
1. 图片与链接使用 {{BASE_URL}} 占位符，构建时替换成实际部署域名。
   之所以不直接用相对路径：相对 URL 支持在 stremio-core 中是 2026-02 才合并的特性，
   老版本客户端会解析失败，因此这里统一转成绝对 URL，兼容性最好。
2. 目录 / meta / stream / subtitles 的文件路径必须与 URL 路径严格对应，
   协议要求形如 /catalog/movie/<catalogId>.json、/stream/movie/<videoId>.json。
3. 剧集 episode 的 video id 形如 demo:series1:1:1（内容 id:季:集）。

用法
----
    python tools/build.py --base-url https://your-domain.com
    python tools/build.py --base-url http://127.0.0.1:7001   # 本地预览
"""
import argparse
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
DIST = ROOT / "dist"


def render_text(text, base_url):
    """替换 {{BASE_URL}} 占位符"""
    return text.replace("{{BASE_URL}}", base_url.rstrip("/"))


def render_json(obj, base_url):
    """递归处理 JSON 中的字符串占位符"""
    if isinstance(obj, str):
        return render_text(obj, base_url)
    if isinstance(obj, list):
        return [render_json(v, base_url) for v in obj]
    if isinstance(obj, dict):
        return {k: render_json(v, base_url) for k, v in obj.items()}
    return obj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--base-url",
        default="http://127.0.0.1:7001",
        help="部署后的访问地址，例如 https://your-domain.com",
    )
    args = ap.parse_args()

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(SRC, DIST)

    # 复制静态资源（海报等）到 dist/assets
    assets_src = ROOT / "assets"
    assets_dst = DIST / "assets"
    assets_dst.mkdir(parents=True, exist_ok=True)
    for f in assets_src.glob("*"):
        if f.is_file():
            shutil.copy2(f, assets_dst / f.name)

    # 渲染所有 json 文件
    count = 0
    for path in DIST.rglob("*.json"):
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        rendered = render_json(data, args.base_url)
        path.write_text(
            json.dumps(rendered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        count += 1

    # 字幕等非 json 静态文件：原样复制，但也要替换其中的占位符（一般没有）
    for path in DIST.rglob("*"):
        if path.is_file() and path.suffix.lower() not in (".json",):
            if path.suffix.lower() in (".srt", ".vtt", ".txt"):
                text = path.read_text(encoding="utf-8", errors="ignore")
                path.write_text(render_text(text, args.base_url), encoding="utf-8")
            elif path.name in ("_headers", "_redirects", "CNAME"):
                # GitHub Pages 的特殊配置文件，需原样保留
                pass

    # 校验：manifest 里声明的 catalog id 必须在 catalog/<type>/ 下有对应文件
    manifest = json.loads((DIST / "manifest.json").read_text(encoding="utf-8"))
    missing = []
    for cat in manifest.get("catalogs", []):
        f = DIST / "catalog" / cat["type"] / f"{cat['id']}.json"
        if not f.exists():
            missing.append(str(f.relative_to(DIST)))
    if missing:
        print("缺失的目录文件: " + ", ".join(missing))
    else:
        print("目录校验通过: 所有 catalog id 都有对应文件")

    print(f"构建完成: {count} 个 JSON -> {DIST}")
    print(f"安装地址: {args.base_url.rstrip('/')}/manifest.json")


if __name__ == "__main__":
    main()
