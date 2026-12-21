# bullobis-hub · Bullobis 仓库索引

把 GitHub 用户 [Bullobis](https://github.com/Bullobis) 的公开仓库收在一页里的静态站点，部署在 Cloudflare Pages（用 Pages Function 代取 GitHub 数据）。

- 线上地址：<https://hub.kevrai.dpdns.org/>（备用：<https://bullobis-hub.pages.dev/>）
- Cloudflare Pages 项目名：`bullobis-hub`
- 仓库：<https://github.com/Bullobis/bullobis-hub>
- 当前收录 7 个公开仓库；草稿、私用中转的仓库以及本站自己的源码仓库 `bullobis-hub` 不上这一页（`data/meta.json` 的 `_exclude`）。私有仓库和 fork 永远不显示。

## 页面怎么工作

- `dist/index.html` 是唯一的页面文件：CSS 和 JS 都内联在里面，没有构建步骤，也没有框架。
- 仓库列表有三个来源，按顺序：
  1. 打开页面时请求站点的 `/api/repos` —— `dist/_worker.js` 是 Cloudflare Pages Function（Advanced Mode），在边缘节点代取 `api.github.com/users/Bullobis/repos`，用 Cache API 缓存 10 分钟，过滤掉私有仓库和 fork 后只返回精简字段。所有访客共用同一份缓存，不受每个访客 IP 60 次/小时的限制。可选环境变量 `GH_TOKEN`：在 Pages 项目里配了就用它调 GitHub（5000 次/小时）；不配也能跑。
  2. `/api/repos` 不通（比如本地直接开文件）时，退回浏览器直接问 GitHub。
  3. 都失败就显示页面里内嵌的快照（`data/repos.json`，由 `scripts/sync.py` 写入 `repo-data` 数据块）。
- 排除名单：`data/meta.json` 顶层的 `_exclude`（仓库名数组，当前是 `kehuiai-transfer` 和 `bullobis-hub`）。`sync.py` 在生成快照时过滤；页面里不写名字，只写仓库名的 32 位 FNV-1a 哈希（`repo-exclude` 数据块），页面和 Worker 返回的数据都会按哈希再过一遍。所以草稿仓库在快照、实时接口两条路里都不会出现。
- 版式：深色底 `#0B0C0E` + 奶白字 + 一个荧光黄绿强调色 `#D8FF4F`（数字图里表示“低于基线”的柱子用 `#FF7A59`）。首屏是 Anton 巨字 BULLOBIS 加一条真实截图带；下面是一条仓库名跑马灯字条；再往下是仓库列表——每行一个整行按钮，巨大的 Anton 仓库名，桌面端悬停跟随光标出预览卡，点击在行内展开笔记、链接、事实表和真实截图。Esc 收起所有面板，`#仓库名` 可直接打开对应仓库。
- 每个仓库的素材全部是各仓库 README 里的真实截图，或仓库自己官网的实拍；`hybrid-engine` 没有 README 截图，展开后是按仓库 `phase_results.json`（`mtp_fixed_w` 字段）画的内联 SVG 柱状图。
- 字体是本地子集（`dist/assets/fonts/*.woff2`，只带页面用到的字），不依赖任何外部字体服务。
- 图片全部是 WebP（`assets/og.jpg` 是 1200×630 的分享预览图），内联 `<img>` 都带 `width`/`height`。

## 目录

```
bullobis-hub/
├── dist/                     # 部署目录，原样上传到 Cloudflare Pages
│   ├── index.html            # 唯一页面（样式、脚本、快照内联）
│   ├── 404.html              # 自定义 404
│   ├── _worker.js            # Pages Function：/api/repos
│   ├── _routes.json          # 只让 /api/* 进 Worker，静态文件不经过它
│   ├── _headers              # 安全响应头 + 静态资源缓存
│   ├── robots.txt / sitemap.xml
│   └── assets/               # WebP 截图、og.jpg、fonts/*.woff2
├── data/
│   ├── github-raw.json       # GitHub API /users/Bullobis/repos 的原始返回（最近一次成功抓取）
│   ├── meta.json             # 人工维护：_exclude + 每个仓库的中文笔记、许可显示名、额外链接
│   ├── repos.json            # sync.py 合并后的结果，页面实际内嵌的数据
│   └── synced.txt            # 最近一次同步日期
├── src/screenshots/          # 做页面素材用的原始 PNG（不部署）
├── scripts/
│   ├── sync.py               # 拉取 GitHub → 合并 meta.json → 写回 index.html 与 data/
│   └── deploy.sh             # 调 wrangler 本地发布 dist/
├── .github/workflows/sync-deploy.yml   # push / 每天定时：同步快照 → 有变化就提交 → 发布
└── README.md
```

## 加了一个新仓库之后

1. 页面打开时会实时取 GitHub，**新仓库不用改代码就会自动出现在列表里**（用 GitHub 的 description，无截图、无笔记）。
2. 想给它补中文短句、截图和笔记：
   - `data/meta.json` 加一条 `note` / `licenseText` / `links`；
   - `dist/index.html` 里 `TAGLINE` 加一句短介绍，`DIM` 加图片宽高，`MEDIA` 加预览图与展开后的图；
   - 图片转成 WebP 放进 `dist/assets/`（`python3` + Pillow：`im.save(out, 'WEBP', quality=80, method=6)`），推荐宽度 1200–1400。
3. 想把它从页面排除（比如草稿仓库），把仓库名加进 `data/meta.json` 的 `_exclude`。

然后：

```bash
python3 scripts/sync.py --offline   # 只合并本地 data/github-raw.json
# 或联网抓最新：GITHUB_TOKEN=... python3 scripts/sync.py
git commit -am "..." && git push      # push 后 GitHub Actions 会自动同步并发布
```

本地手动发布（Actions 不可用时）：

```bash
export CLOUDFLARE_API_TOKEN=...      # 需要 Pages: Edit 权限
export CLOUDFLARE_ACCOUNT_ID=567a1fff2d22ba47783dd6b710640629
bash scripts/deploy.sh "commit message"
```

## 自动发布（GitHub Actions）

`.github/workflows/sync-deploy.yml`：push 到 `main`、每天 UTC 03:17（北京时间 11:17）或手动触发（workflow_dispatch）时：

1. `python3 scripts/sync.py`（用内置 `GITHUB_TOKEN`）更新快照；
2. `data/` 或 `dist/index.html` 有变化就自动 commit 并 push 回 `main`；
3. `cloudflare/wrangler-action` 执行 `pages deploy dist --project-name=bullobis-hub --branch=main`。

需要的仓库 Secrets：`CLOUDFLARE_API_TOKEN`、`CLOUDFLARE_ACCOUNT_ID`。可选：在 Cloudflare Pages 项目的 Variables and Secrets 里加 `GH_TOKEN`（只读公开仓库的 GitHub PAT），让 `/api/repos` 用认证配额。

## 自定义域名

`hub.kevrai.dpdns.org` 通过两条记录指到 Pages：

- Pages 项目 `bullobis-hub` 的 Custom domains 里有 `hub.kevrai.dpdns.org`
- 区域 `kevrai.dpdns.org` 的 DNS 里有一条代理状态（橙色云）的 CNAME：`hub` → `bullobis-hub.pages.dev`

## 页面上的内容口径

- 列表里每行的一句话简介是 `dist/index.html` 里的 `TAGLINE`（按各仓库 README 写成中文短句），不是照抄 GitHub 的 description；不在 `TAGLINE` 里的仓库（比如实时同步来的新仓库）才退回用 GitHub description。
- 展开后的「笔记」在 `data/meta.json` 里，是按各仓库 README 写的摘要；版本号、数字随 README 更新（当前：hybrid-engine v1.8.0、kevrai-omni v4.19.4、deepseek-local APK 3.27、screen-as-chip APK v1.7、流浪地球：火种 v6、果蝇的一生 APK 89 KB）。
- 许可：`kevrai-omni` 是 Kevrai Omni Community License v2.5；`wandering-earth-fire` 原创代码 MIT，第三方模型见其 NOTICE（运载车模型不可商用）。
- 页面上显示的「仓库 / 星标 / 主语言 / 快照日期」由页面脚本按当前列表实时计算；`sync.py` 把快照日期写进 `<dd id="s-synced">`，改版时别改这个标记。
