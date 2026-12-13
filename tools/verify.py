"""
静态插件协议一致性自检。

检查项
------
1. manifest.json 是否包含协议要求的全部必填字段
2. 每个 catalog 声明的 id 是否有对应的 catalog/<type>/<id>.json
3. catalog 中的每个条目 id，是否有对应的 meta/<type>/<id>.json
4. meta 中的每个 video id，是否有对应的 stream/<type>/<videoId>.json
5. subtitles 声明的资源类型，是否有对应字幕文件
6. 文件名是否包含 Windows 非法字符（冒号等），会导致跨平台问题
7. JSON 语法是否正确

用法:
    python tools/verify.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"

ILLEGAL_WIN_CHARS = set('<>:"/\\|?*')

errors = []
warnings = []
checks = 0


def fail(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        fail(f"JSON 解析失败 {path.relative_to(DIST)}: {e}")
        return None


def check():
    global checks

    if not DIST.exists():
        fail("dist 目录不存在，请先运行 python tools/build.py")
        return

    # 1. manifest 必填字段
    mpath = DIST / "manifest.json"
    if not mpath.exists():
        fail("缺少 manifest.json")
        return
    manifest = load_json(mpath)
    if manifest is None:
        return

    for field in ("id", "version", "name", "description", "resources", "types", "catalogs"):
        checks += 1
        if field not in manifest:
            fail(f"manifest 缺少必填字段: {field}")

    # id 格式应为点分隔
    checks += 1
    if "." not in manifest.get("id", ""):
        warn(f"manifest.id 不含点分隔符: {manifest.get('id')}")

    # 2. catalog 文件存在性
    catalog_items = {}  # (type, id) -> meta entry
    for cat in manifest.get("catalogs", []):
        checks += 1
        ctype, cid = cat.get("type"), cat.get("id")
        if not ctype or not cid:
            fail(f"catalog 条目缺少 type 或 id: {cat}")
            continue
        f = DIST / "catalog" / ctype / f"{cid}.json"
        if not f.exists():
            fail(f"缺少目录文件: catalog/{ctype}/{cid}.json")
            continue
        data = load_json(f)
        if data is None:
            continue
        if "metas" not in data:
            fail(f"catalog/{ctype}/{cid}.json 缺少 metas 字段")
            continue
        for meta in data["metas"]:
            catalog_items[(meta.get("type"), meta.get("id"))] = meta
            # 目录条目的必填字段
            for fld in ("id", "type", "name", "poster"):
                checks += 1
                if not meta.get(fld):
                    fail(f"catalog/{ctype}/{cid}.json 条目缺少 {fld}: {meta.get('id')}")

    # 3. meta 文件存在性
    video_ids = []
    for (ctype, mid), meta in catalog_items.items():
        checks += 1
        mf = DIST / "meta" / ctype / f"{mid}.json"
        if not mf.exists():
            fail(f"缺少详情文件: meta/{ctype}/{mid}.json")
            continue
        mdata = load_json(mf)
        if mdata is None:
            continue
        if "meta" not in mdata:
            fail(f"meta/{ctype}/{mid}.json 缺少 meta 字段")
            continue
        body = mdata["meta"]
        for fld in ("id", "type", "name"):
            checks += 1
            if not body.get(fld):
                fail(f"meta/{ctype}/{mid}.json 缺少 {fld}")
        # 收集 video id：显式 videos 数组，或默认等于 meta id
        if body.get("videos"):
            for v in body["videos"]:
                if v.get("id"):
                    video_ids.append((ctype, v["id"]))
        else:
            video_ids.append((ctype, body.get("id")))

    # 4. stream 文件存在性
    for ctype, vid in video_ids:
        if not vid:
            continue
        checks += 1
        sf = DIST / "stream" / ctype / f"{vid}.json"
        if not sf.exists():
            fail(f"缺少播放源文件: stream/{ctype}/{vid}.json")
            continue
        sdata = load_json(sf)
        if sdata is None:
            continue
        if "streams" not in sdata:
            fail(f"stream/{ctype}/{vid}.json 缺少 streams 字段")
            continue
        if not sdata["streams"]:
            warn(f"stream/{ctype}/{vid}.json 的 streams 为空数组")
        for st in sdata["streams"]:
            has_src = any(
                st.get(k) for k in ("url", "ytId", "infoHash", "externalUrl", "nzbUrl")
            )
            checks += 1
            if not has_src:
                fail(f"stream/{ctype}/{vid}.json 中的播放源缺少 url/ytId/infoHash/externalUrl")

    # 5. subtitles 文件存在性
    sub_resources = [
        r for r in manifest.get("resources", [])
        if (r.get("name") if isinstance(r, dict) else r) == "subtitles"
    ]
    for sub_dir in (DIST / "subtitles").rglob("*"):
        if sub_dir.is_file() and sub_dir.suffix == ".json":
            sdata = load_json(sub_dir)
            if sdata and "subtitles" not in sdata:
                fail(f"{sub_dir.relative_to(DIST)} 缺少 subtitles 字段")
            if sdata:
                for s in sdata["subtitles"]:
                    checks += 1
                    if not s.get("url"):
                        fail(f"{sub_dir.relative_to(DIST)} 的字幕项缺少 url")
                    elif s["url"].startswith("http"):
                        pass
    if not sub_resources:
        warn("manifest 未声明 subtitles 资源")

    # 6. 文件名非法字符检查
    for p in DIST.rglob("*"):
        if p.is_file():
            checks += 1
            bad = ILLEGAL_WIN_CHARS & set(p.name)
            if bad:
                fail(f"文件名含 Windows 非法字符 {bad}: {p.relative_to(DIST)}")

    # 7. 全部 json 语法
    for p in DIST.rglob("*.json"):
        checks += 1
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:
            fail(f"JSON 语法错误 {p.relative_to(DIST)}: {e}")

    # 8. 占位符残留检查
    for p in DIST.rglob("*.json"):
        checks += 1
        if "{{BASE_URL}}" in p.read_text(encoding="utf-8"):
            fail(f"未替换的占位符: {p.relative_to(DIST)}")

    # 输出
    print(f"检查项: {checks}")
    if warnings:
        print(f"\n警告 ({len(warnings)}):")
        for w in warnings:
            print(f"  ! {w}")
    if errors:
        print(f"\n错误 ({len(errors)}):")
        for e in errors:
            print(f"  x {e}")
        sys.exit(1)
    print("\n全部检查通过 ✓")


if __name__ == "__main__":
    check()
