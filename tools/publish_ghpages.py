"""
发布到 GitHub Pages（gh-pages 分支方案）。

为什么用 gh-pages 分支而不是 GitHub Actions？
---------------------------------------------
GitHub Actions 的 workflow 文件推送需要 token 带 `workflow` scope，
普通 OAuth token 没有该权限时会被拒绝（GitHub 返回 404 隐藏权限细节）。
gh-pages 分支方案只需要普通 push 权限，任何 token 都能用。

用法
----
    python tools/publish_ghpages.py --repo 17683813062/stremio-addon

前置条件
--------
1. 本机已安装 git
2. 已配置 GitHub 凭据（credential helper 或 token）
3. 仓库已存在且至少有一次提交
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def run(cmd, cwd=None, check=True, capture=False):
    result = subprocess.run(
        cmd,
        cwd=cwd,
        shell=True,
        capture_output=capture,
        text=True,
    )
    if check and result.returncode != 0:
        out = (result.stdout or "") + (result.stderr or "")
        print(f"命令失败: {cmd}\n{out}", file=sys.stderr)
        sys.exit(result.returncode)
    return result.stdout.strip() if capture else result.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="仓库标识，如 用户名/仓库名")
    ap.add_argument("--base-url", default=None, help="覆盖默认的 Pages 地址")
    ap.add_argument("--token", default=None, help="GitHub token（不传则用 git 凭据助手）")
    args = ap.parse_args()

    if not DIST.exists():
        print("dist 不存在，请先运行: python tools/build.py", file=sys.stderr)
        sys.exit(1)

    base_url = args.base_url or f"https://{args.repo.split('/')[0]}.github.io/{args.repo.split('/')[1]}"

    print(f"1/4 构建静态产物 -> BASE_URL = {base_url}")
    run(f'python "{ROOT / "tools" / "build.py"}" --base-url "{base_url}"')

    print("2/4 协议一致性自检")
    run(f'python "{ROOT / "tools" / "verify.py"}"')

    print("3/4 准备 gh-pages 分支内容")
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)

        # 构建产物（.git 后缀目录需排除）
        for item in DIST.iterdir():
            if item.name == ".git":
                continue
            dest = tmpdir / item.name
            if item.is_dir():
                shutil.copytree(item, dest)
            else:
                shutil.copy2(item, dest)

        # Pages 需要 404 回退（可选，放一个简单页面）
        if not (tmpdir / "404.html").exists():
            (tmpdir / "404.html").write_text(
                "<!doctype html><meta charset=utf-8>"
                "<title>404</title><h1>404</h1>"
                "<p>此为 Stremio 静态插件仓库，访问 "
                "<a href='/stremio-addon/manifest.json'>manifest.json</a>。</p>",
                encoding="utf-8",
            )

        run("git init -b gh-pages", cwd=tmpdir)
        run("git add -A", cwd=tmpdir)
        run(
            'git -c user.name="Pages Deploy" -c user.email="pages@local" '
            "commit -q -m \"deploy: publish static addon to gh-pages\"",
            cwd=tmpdir,
        )

        print("4/4 推送到 gh-pages 分支")
        remote = f"https://github.com/{args.repo}.git"
        if args.token:
            import base64

            auth = base64.b64encode(f"x-access-token:{args.token}".encode()).decode()
            run(
                f'git push --force "https://x-access-token:{args.token}@github.com/'
                f'{args.repo}.git" gh-pages:gh-pages',
                cwd=tmpdir,
            )
        else:
            run(f'git push --force "{remote}" gh-pages:gh-pages', cwd=tmpdir)

    print("\n发布完成")
    print(f"  Pages 地址:   {base_url}/")
    print(f"  插件安装地址: {base_url}/manifest.json")
    print(f"  仓库地址:     https://github.com/{args.repo}")


if __name__ == "__main__":
    main()
