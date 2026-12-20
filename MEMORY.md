# MEMORY - PersonWebsite

## 2026-05-21 P1 脚手架

- 创建项目目录与 `config/sections.yaml` 板块注册表
- 简历流程：`content/source/resume.pdf` → `extract_resume.py` → `content/resume.md`
- 文章：从 thoughts `Article/EP *.md` 同步；架构按 ~2000 篇分页 + 增量构建设计
- UI：P2 使用 frontend-design skill，Tone 暂定 Editorial
- GitHub 仓库与 Pages workflow：P5 待创建

## 2026-05-21 PRD + 简历可扩展

- 新增 **PRD.md**（SSOT）；工作流：先 PRD 后代码
- 新增 **`.cursor/skills/personwebsite-prd/SKILL.md`**（项目内 PRD-first skill）
- 社区 `generate-requirements` 仅作方法论参考，不全量引入
- 已从 `resume.pdf` 生成 `content/resume.md`（实习经历）；`## 工作经历` 支持入职后顶部追加正式工作
- `extract_resume.py` 输出 `resume_extracted.txt`，不自动覆盖 resume.md

## 2026-05-21 PRD v0.3 + 简历总-分

- 用户反馈：PRD 太研发化 → 重写为产品可读版（v0.3）
- 简历：按「总-分」重写，非 PDF 直贴；量化结果 **加粗**
- 美团/得物：多方向用小标题 + 总 + 分

## 2026-05-21 PRD v0.5 Agent 可读

- PRD 附录 D：Agent 维护指南（启动清单、仓库地图、任务分类、Invariant、构建常错点）
- 第一节双读者阅读顺序；skill / SYSTEM 指向附录 D；v0.5.1 去掉 § 交叉引用

## 2026-05-21 P2–P4 站点构建

- P2：`site/styles`（Editorial）、`templates/`、`resume-i18n.js`
- P3：`sync_articles.py` 同步 EP 001–003 → `content/articles/` + manifest
- P4：`build.py` 输出 `docs/`（首页、简历中英切换、文章列表/详情）
- 本地：`python scripts/sync_articles.py` → `python scripts/build.py` → `python scripts/preview.py`

## 待办

- [x] resume.pdf → resume.md 初稿
- [x] P2 site/ 视觉
- [x] P3 sync + benchmark 2000
- [x] P4 build.py
- [x] P5 push + Pages
- [x] P1b：PDF 重抽对照；resume.md 为展示 SSOT

## 2026-07-26 EP004/005 已同步

- 从 thoughts 同步 EP 004（情绪困境）、EP 005（告别）；清理旧 slug
- content/articles 与 docs/articles 含 EP 001–005；debug_site 全通过
- commit 92b5ddb + edb6b9d；已 push origin main；公网 articles 已含 EP001–005（新标题）

## 2026-08-29 视觉巡检：通栏顶栏 + 贴底页脚

- 首页短内容时页脚浮在半空、顶栏分割线未拉满视口 → 半屏感
- 顶栏/页脚通栏；`body` flex 让页脚贴底；`--page-max` 72rem → 80rem

## 2026-08-29 取消文章 65ch 窄栏

- 上次居中改动未 push，线上仍半屏；现取消详情页 65ch，文章与 `site-main` 同宽并推送

## 2026-08-23 文章栏居中

- 详情页 `article:not(.resume-page)` 保持 65ch，改为左右 auto 居中；简历仍铺满

## 2026-08-23 同步 EP008/009

- thoughts 新增 EP 008（无聊的周末）、EP 009（荒诞感）；sync + build 后待 push

## 2026-08-15 分节数字改为二级标题

- 构建：`## 1` → `h2.article-section-num`（约 22px）；原文仍只写单独成行的数字

## 2026-08-15 基础格式分列公众号 / 网站

- thoughts `Article/基础格式.md` 拆成：写的时候共用、一、公众号、二、个人网站、给 Agent
- PersonWebsite PRD v0.5.5 / SYSTEM 指向该文件第二节为网站排版 SSOT

## 2026-08-15 文章阅读栏 / 分节线 / text-wrap

- 详情页 `article:not(.resume-page)` 约 65ch；简历仍铺满
- `hr` 短居中细线；标题 `text-wrap: balance`，正文 `pretty`

## 2026-08-15 文章分节数字为三级标题

- 原文单独成行的 `1` `2`… 构建时转为 `h3.article-section-num`（不改 thoughts / content MD）
- 样式对齐基础格式：约 18px、段前 28px、段后 10px；首节紧接文题

## 2026-08-15 P1b + 2000 压测 + EP006/007

- P1b：已读 `content/source/resume.pdf`，`extract_resume.py` → `resume_extracted.txt`；**未覆盖**结构化 `content/resume.md`（frontmatter `updated: 2026-08-15`，`source: pdf+manual`）
- `benchmark_build.py`：`-n 2000 --sample-full 50` → build **~11.3s**，docs 约 **2.6 MB**、详情页 2000；压测后自动恢复真实 content
- sync：EP 001–007（含迷茫、念头）；重建 docs 待 push

## 2026-12-20 P5 文章导入闸门

- `sync_articles.py` 改为 `preview --source <路径>`（只读）与 `import --source <路径> --approve <ep/slug>`（按篇明确批准）；不再默认全量覆盖。`--exclude <源文件名>` 可在本次预览/导入跳过指定源文件（不移动、不改写源）。
- `source_dir` 绝对路径从 manifest 移除；manifest 记录已批准副本与 sha256。源路径可配置，文档示例用相对路径。
- 重号或 slug 冲突即停且零写入；缺源保留站内副本不自动下架；已有 slug 固定，改标题不改 URL；未批准草稿不进 manifest 或 docs。
- `build.py` 无 manifest 时在删 docs 前显式报错，不用 glob 兜底；legacy manifest 可读。
