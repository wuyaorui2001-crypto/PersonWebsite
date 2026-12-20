# SYSTEM - PersonWebsite AI 操作指南

> 版本: v0.3
> 更新: 2026-12-20

---

## 30 秒速览

**PRD-first（强制）**：先读并更新 [`PRD.md`](PRD.md)，再改代码。Skill：`.cursor/skills/personwebsite-prd/SKILL.md`。

| 文档 | 读者 | 内容 |
|------|------|------|
| `PRD.md` 第一至七节 | 站长 | 产品、内容规则、发布 |
| `PRD.md` **附录 D** | **Agent** | 路径地图、任务分类、不可违反约定 |
| `SYSTEM.md` | Agent | 下面各场景的**命令** |

**站长日常发布**：见 PRD **第六节 6.4**；Agent 场景表见 PRD **附录 D 的 D.3**。

**这是什么**：个人品牌静态站 — 简历 + EP 文章，GitHub Pages 发布。

**内容源**：
- 简历：`content/resume.md`（主维护）；原件 `content/source/resume.pdf`
- 文章：外部源目录（示例相对路径 `../thoughts/Article/`，由 `--source` 传入）→ preview 只读检查 → 用户按篇批准 → import 到 `content/articles/`。**`manifest.json` 是站内已批准副本清单**。

**扩展方式**：改 `config/sections.yaml` 注册新板块，加 `content/<板块>/`，无需推翻构建器。

**改 UI**：必须先读 `frontend-design` skill，再改 `site/`。

---

## 标准 SOP

### 场景 A：用户更新简历 PDF

1. 若结构变化 → **先更新 PRD.md 第六节（简历）**
2. 确认 `content/source/resume.pdf`
3. `python scripts/extract_resume.py` → 查看 `resume_extracted.txt`
4. 更新 `content/resume.md`（保留 frontmatter/changelog）；正式工作追加在 `## 工作经历` **顶部**
5. `python scripts/build.py` → 按需 push

### 场景 B：用户只改简历文字（含入职后追加正式工作）

1. 只编辑 `content/resume.md`：`# 中文` 与 `# English` 两段同步改
2. 更新 `updated` 与 `changelog`
3. `python scripts/build.py`

### 场景 B2：简历中英切换（网页）

- 简历页固定按钮切换中文 / English（见 PRD 6.1.2）
- 构建时按 `<!-- RESUME_LANG:zh -->` / `<!-- RESUME_LANG:en -->` 从同一文件切出两段，由前端 JS 切换显示

### 场景 C：预览并导入个人文章

1. 只读预览：`python scripts/sync_articles.py preview --source ../thoughts/Article`
   - 看新增、改稿、标题变化、缺失、重复编号、链接变化；预览不写文件。
2. 把要导入的篇目交给用户确认（ep 或旧 slug）；用户明确批准后执行：
   `python scripts/sync_articles.py import --source ../thoughts/Article --approve ep-001-答案`
   - `--approve` 可重复或逗号分隔；默认不提供批准就不写。
   - 若源目录中确有要保留的废弃稿，可给 preview 和 import 同时加 `--exclude "EP 015 无题（废弃）.md"`：只在本次预览/导入跳过该源文件，不移动、不改写源文件。3. `python scripts/build.py`（**先批准导入再 build**，否则列表缺新篇）。

规则：同一编号重号或 slug 冲突 → 退出非零并零写入；来源缺失 → 保留站内已批准副本，不自动删除；已有 slug 固定，改标题只改显示标题、不改 URL；未批准草稿不进 manifest，也不会进 docs。无 `manifest.json` 时 build 直接报错，不按文件名 glob 兜底。

### 场景 F：Debug 全站检查

```bash
python scripts/debug_site.py
```

日志：`debug-c68ecd.log`（NDJSON）。通过后再 push。

### 场景 D：新增板块（如工作复盘）

1. 在 `config/sections.yaml` 增加 section，`enabled: true`
2. 创建 `content/work-retrospective/` 并放入 Markdown
3. 如需新模板，在 `site/templates/` 增加并在 `build.py` 注册 builder
4. `python scripts/build.py`

### 场景 E：2000 篇规模压测

```bash
python scripts/benchmark_build.py
```

---

## 强制规则

| 检查项 | 规则 |
|--------|------|
| 文章内容 | 展示站内已批准副本的原文，构建时不调用 AI 改写 |
| 简历 | `resume.md` 为展示源；PDF 仅作抽取输入 |
| UI 修改 | 遵循 frontend-design skill，禁止 Inter/紫渐变等通用 AI 审美 |
| 文章排版 | SSOT：thoughts `Article/基础格式.md` 网站一节；实现见 `site/styles/`；分节数字 → `h2.article-section-num` |
| 路径 | GitHub Pages 使用 `docs/` 下父子目录 `*/index.html` |
| Git | 仅在用户明确要求时 commit/push |
| 文章导入 | 先 preview → 用户按篇明确批准 → import；未批准草稿不导入；重号/slug 冲突即停；缺源不下架；旧 slug 不变 |
| 路径与 manifest | 文档只写仓库相对路径；源路径可配（`--source`）；manifest 不写源绝对路径；缺 manifest 时 build 显式报错，不 glob 兜底 |

---

## 板块注册表

见 [`config/sections.yaml`](config/sections.yaml)。

当前启用：`home`、`resume`、`articles`  
预留：`work-retrospective`（`enabled: false`）

---

## 关联项目

| 项目 | 路径 |
|------|------|
| thoughts | 相邻仓库的 `Article/`（本地示例：`../thoughts/Article/`） |
| agent-workspace | 本机另行配置；不在规则里写死盘符 |

---

## GitHub Pages URL 结构

| 路径 | 文件 |
|------|------|
| `/PersonWebsite/` | `docs/index.html` |
| `/PersonWebsite/resume/` | `docs/resume/index.html` |
| `/PersonWebsite/articles/` | `docs/articles/index.html` |
| `/PersonWebsite/articles/page/1/` | `docs/articles/page/1/index.html` |
| `/PersonWebsite/articles/{slug}/` | `docs/articles/{slug}/index.html` |

---

## 脚本状态

| 脚本 | 状态 | 说明 |
|------|------|------|
| `extract_resume.py` | 已实现 | PDF → `resume_extracted.txt`（**不覆盖** `resume.md`） |
| `sync_articles.py` | 已实现 | `preview --source` 只读；`import --source ... --approve ...` 按篇导入并更新 manifest |
| `build.py` | 已实现 | 读 sections.yaml → `docs/` |
| `benchmark_build.py` | 已实现 | 合成 N 篇假文压测构建；默认可 `-n 2000` |
| `preview.py` | 已实现 | 本地预览 `docs/` |
