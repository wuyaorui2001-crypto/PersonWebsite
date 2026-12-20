# PersonWebsite

> 个人站点：简历 + 个人文章，静态构建，发布到 GitHub Pages。本文件是入口概览，不复制动态数字或完整规则。

## 先读这些

| 文件 | 用途 |
|------|------|
| [`PRD.md`](PRD.md) | 产品与内容规则（SSOT）；Agent 看附录 D |
| [`SYSTEM.md`](SYSTEM.md) | 命令级 SOP、文章导入闸门 |
| [`DEPLOY.md`](DEPLOY.md) | 首次 push / 开启 GitHub Pages |
| [`content/articles/manifest.json`](content/articles/manifest.json) | 站内已批准文章清单 |

**改功能/结构前先改 PRD，再改代码。**

## 恢复与离线运行

```bash
git clone https://github.com/wuyaorui2001-crypto/PersonWebsite.git
cd PersonWebsite
python -m pip install -r requirements.txt
python scripts/build.py
```

然后按 [`DEPLOY.md`](DEPLOY.md) 或 `.github/workflows/pages.yml` 发布。路径按本机实际位置来，不在文档和 manifest 中写死盘符。**无 thoughts 也能用站内已批准副本构建**；无需插件、Obsidian、hook 或联网服务。`python scripts/preview.py` 可本地预览；发布需要网络和 GitHub Pages。

## 文章导入（先预览，再按篇批准）

```bash
python scripts/sync_articles.py preview --source ../thoughts/Article
python scripts/sync_articles.py import --source ../thoughts/Article --approve ep-001-答案
python scripts/build.py
```

- `preview` 只读：列新增、改稿、标题变化、缺失、重复编号和链接变化。
- 只有用户明确批准的文章才能 `import`；未批准草稿不会进入 `manifest.json` 或 `docs/`。
- 重号或 slug 冲突会退出非零且写零文件；来源缺失不会删除已批准副本。
- 已发布文章固定原 slug，改标题不改 URL。无 `manifest.json` 时 build 直接报错，不按文件名自动公开。
- 源路径可配置（`--source`，也可用 `PERSONWEBSITE_ARTICLE_SOURCE`）；示例用相对路径。
- 要保留源目录里的废弃稿时，给 preview 和 import 加 `--exclude "源文件名"`：只在本次跳过该文件，不移动、不改写源文件。

## 本地预览与发布

```bash
python scripts/build.py
python scripts/preview.py
```

浏览器打开 `http://127.0.0.1:8080/PersonWebsite/`。发布：按 [PRD 6.4](PRD.md#64-发布到线上日常维护必记) `git push` → GitHub Actions → GitHub Pages。

## 目录结构

```
PersonWebsite/
├── config/sections.yaml    # 板块注册（可扩展）
├── content/
│   ├── source/resume.pdf   # 用户放置的原件（gitignore）
│   ├── resume.md           # 简历主文档（上中文 / 下 English）
│   └── articles/           # 已批准 EP 副本 + manifest.json
├── site/                   # 模板与样式
├── scripts/                # 抽取 / 导入 / 构建 / 压测 / 预览
├── tests/                  # 导入闸门测试
└── docs/                   # 构建产物（Pages 根目录）
```

## 状态

阶段/验收结论以 PRD 第十节变更记录和各阶段报告为准；README 不再维护状态表。
