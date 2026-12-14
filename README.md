# 静态影视播放插件（纯 JSON，零后端）

一个**完全不需要服务器逻辑**的 Stremio 插件示例。全部由 JSON 文件构成，部署到任意静态托管（GitHub Pages / Vercel / Netlify / 对象存储 + CDN）即可使用。

包含：4 部电影 + 1 部 3 集剧集 + 多画质播放源 + 中英字幕 + 用户配置项。

---

## 在线地址（全部插件统一汇总）

本插件已并入统一仓库 `movie-hub`。**所有影视插件的在线地址**汇总在 `movie-hub/README.md`，这里一并列出：

| 插件 | manifest.json 地址 | 说明 |
|---|---|---|
| 橘子TV · 实时影视 | `https://17683813062.github.io/movie-hub/juzitv87/manifest.json` | 零后端、运行时获取、剧集完整 |
| 韩小圈影视 | `https://17683813062.github.io/movie-hub/jennyhow/manifest.json` | 静态预生成 + 直连 CDN |
| **本插件（静态示例）** | `https://17683813062.github.io/movie-hub/demo/manifest.json` | 教学演示数据 |
| 旧地址（仍可用） | `https://17683813062.github.io/stremio-addon/manifest.json` | 迁移前的独立仓库 |

网页壳子：`https://17683813062.github.io/stremio-web-player/`

---

## 一、核心原理

静态插件的**文件路径直接映射 URL 路径**。协议要求的每类资源，文件放在对应位置即可：

| 协议端点 | 对应文件路径 |
|---|---|
| `GET /manifest.json` | `manifest.json` |
| `GET /catalog/movie/<catalogId>.json` | `catalog/movie/<catalogId>.json` |
| `GET /catalog/series/<catalogId>.json` | `catalog/series/<catalogId>.json` |
| `GET /meta/movie/<contentId>.json` | `meta/movie/<contentId>.json` |
| `GET /meta/series/<contentId>.json` | `meta/series/<contentId>.json` |
| `GET /stream/movie/<videoId>.json` | `stream/movie/<videoId>.json` |
| `GET /stream/series/<videoId>.json` | `stream/series/<videoId>.json` |
| `GET /subtitles/movie/<contentId>.json` | `subtitles/movie/<contentId>.json` |

两条硬性规则：

1. **`catalogs` 里声明的每个 `id`，必须有对应的 catalog 文件**。漏一个，那个目录就是空白。
2. **每个内容条目都要有 meta 和 stream 文件**。点了没反应，八成是这里缺文件。

## 二、目录结构

```
static-movie-addon/
├── src/                       # 模板源文件（含 {{BASE_URL}} 占位符）
│   ├── manifest.json
│   ├── catalog/
│   │   ├── movie/demo-movies.json
│   │   └── series/demo-series.json
│   ├── meta/
│   │   ├── movie/demo_bbb.json          # 详情页
│   │   └── series/demo_series1.json     # 详情页（含 videos 数组）
│   ├── stream/
│   │   ├── movie/demo_bbb.json          # 播放源
│   │   └── series/demo_series1_s1e1.json
│   └── subtitles/
│       ├── movie/demo_bbb.json          # 字幕索引
│       └── movie/demo_bbb.srt           # 字幕文件本体
├── assets/                    # 海报等静态资源
├── tools/
│   ├── build.py               # 渲染模板 -> dist
│   ├── serve.py               # 本地预览服务器（带 CORS）
│   ├── verify.py              # 协议一致性自检
│   └── make_posters.py        # 生成海报 PNG
└── dist/                      # 构建产物，可直接部署
```

## 三、快速开始

```bash
# 1. 生成海报（可选，已生成过）
python tools/make_posters.py

# 2. 构建（把占位符替换成实际域名）
python tools/build.py --base-url http://127.0.0.1:7001

# 3. 本地预览
python tools/serve.py
```

然后在 Stremio 插件页填入 `http://127.0.0.1:7001/manifest.json`。

自检：

```bash
python tools/verify.py
```

会校验 manifest 必填字段、catalog/meta/stream 文件的对应关系、播放源是否含有效地址、文件名是否含 Windows 非法字符、占位符是否残留等 135 项。

## 四、部署

### GitHub Pages — gh-pages 分支方案（推荐，已实际使用）

一条命令完成"构建 → 自检 → 推送站点"：

```bash
python tools/publish_ghpages.py --repo 你的用户名/仓库名
```

脚本会：构建产物（自动把 `{{BASE_URL}}` 替换成 `https://你的用户名.github.io/仓库名`）→ 跑协议自检 → 把 `dist/` 提交到 `gh-pages` 分支并推送。

首次使用需在仓库 Settings → Pages 把 Source 选为 **Deploy from a branch**，分支选 `gh-pages`、目录选 `/ (root)`。

也可以手动走一遍：

```bash
python tools/build.py --base-url https://你的用户名.github.io/仓库名
python tools/verify.py
# 然后把 dist/ 内容推到 gh-pages 分支根目录
```

> **为什么不默认用 GitHub Actions？** Actions 的 workflow 文件推送需要 token 带 `workflow` scope，普通 OAuth token 没有该权限，GitHub 会返回 404 拒绝（隐藏权限细节，容易误判成路径问题）。gh-pages 分支方案只需普通 push 权限，任何 token 都能用。若你的 token 有 `workflow` scope，用 Actions 也能自动构建，无需手动跑脚本。

### GitHub Pages — Actions 方案（token 有 workflow 权限时）

在 `.github/workflows/deploy.yml` 中配置：

```yaml
name: Deploy to GitHub Pages
on:
  push:
    branches: [main]
permissions:
  contents: read
  pages: write
  id-token: write
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.12' }
      - run: python tools/make_posters.py
      - run: python tools/build.py --base-url "https://${{ github.repository_owner }}.github.io/${{ github.event.repository.name }}"
      - run: python tools/verify.py
      - uses: actions/upload-pages-artifact@v3
        with: { path: dist }
  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@v4
```

然后在 Settings → Pages 把 Source 选为 **GitHub Actions**。

### Vercel / Netlify

把 `dist/` 作为发布目录，构建命令填 `python tools/build.py --base-url <你的域名>`，输出目录填 `dist`。`vercel.json` 已预置构建命令与 CORS 头。

### 对象存储 + CDN（腾讯云 COS / 阿里云 OSS）

上传 `dist/` 全部内容到存储桶，开启静态网站托管并配置 CDN 域名，用 CDN 域名作为 `--base-url`。

### 提交到 Stremio 社区目录

部署完成后，把 manifest 的公网地址提交到官方表单：
https://stremio.github.io/stremio-publish-addon/index.html

## 五、关键设计说明

### 为什么用绝对 URL 而不是相对路径

相对路径（`assets/poster.png`）的解析支持是 stremio-core 在 2026-02 才合并的特性（PR #927），老版本客户端会反序列化失败。所以模板里统一写 `{{BASE_URL}}`，构建时替换为绝对地址，兼容性最好。

### 为什么 ID 用 `demo_` 前缀而不是 `demo:`

Stremio 惯例是 `内容ID:季:集`，但 **Windows 文件名不允许冒号**，直接用会导致跨平台问题（我构建时就踩到了）。因此这里用 `demo_series1_s1e1` 这类无冒号 ID。若部署在 Linux 环境且客户端版本较新，可自行改回冒号写法。

### `idPrefixes` 的作用

manifest 里 `idPrefixes: ["demo_"]` 表示只有 ID 以 `demo_` 开头的请求才会发到这个插件。这是多插件共存的关键——用 `tt` 前缀（IMDB ID）可与 Cinemeta 等官方插件共享数据；用自定义前缀则插件完全独立。

### 剧集的 episodes 怎么组织

`meta/series/demo_series1.json` 的 `videos` 数组列出每一集，每集的 `id` 独立：

```json
"videos": [
  { "id": "demo_series1_s1e1", "title": "第 1 集", "season": 1, "episode": 1 },
  { "id": "demo_series1_s1e2", "title": "第 2 集", "season": 1, "episode": 2 }
]
```

每集对应一个 `stream/series/<videoId>.json` 文件。`bingeGroup` 相同则追剧时自动续播同画质源。

### 播放源支持的类型

| 字段 | 用途 |
|---|---|
| `url` | HTTP/HTTPS 直链 |
| `ytId` | YouTube 视频 ID，用内置播放器播放 |
| `infoHash` + `fileIdx` | 种子（P2P） |
| `externalUrl` | 跳转到外部网页 |
| `nzbUrl` / `rarUrls` / `zipUrls` | Usenet / 压缩包直链 |
| `behaviorHints.bingeGroup` | 追剧时自动匹配同一组 |
| `behaviorHints.notWebReady` | URL 非 MP4 或不支持 HTTPS 时需设为 true |
| `behaviorHints.countryWhitelist` | 地区限制，小写 ISO 3166-1 alpha-3 |

字幕建议同时提供 `videoHash`（OpenSubtitles 哈希）和 `videoSize`（字节数），否则匹配率会低。

## 六、常见问题

**目录空白** — `catalogs` 里声明的 id 与实际文件名不一致，或文件路径的 type 段与内容 type 不符。

**点了没反应** — 内容 id 没有对应的 `meta/` 或 `stream/` 文件。用 `tools/verify.py` 一查就知道。

**安装后提示无效** — manifest JSON 语法错误，或缺少 `id`/`version`/`name`/`description`/`resources`/`types`/`catalogs` 任一必填字段。

**跨域被拦** — 静态托管必须返回 `Access-Control-Allow-Origin: *`。本地用 `tools/serve.py` 已内置该头。

**图片不显示** — poster 建议 PNG，比例 1:0.675 或 1:1，文件小于 100KB（推荐 50KB 内）。本项目生成的每张约 1.6KB。

## 七、扩展建议

- 加内容：改 `catalog/` 加条目 → 加 `meta/` 和 `stream/` 文件 → 跑 `verify.py` → 重新 build
- 换片源：改 `stream/` 里的 `url` 即可
- 多语言字幕：在 `subtitles/<type>/` 下加 `.srt` 文件，并在对应 `.json` 里登记

## 关于示例素材

示例使用的视频均为公开测试素材（test-videos.co.uk、W3C、Blender 开源电影），版权清晰可自由使用。实际开发请使用自己拥有版权或授权的片源，并遵守所在地区的版权法规。
