#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""预览、按篇批准并导入 EP 系列文章到 content/articles/。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "content" / "articles"
MANIFEST_PATH = OUT_DIR / "manifest.json"
EP_PATTERN = re.compile(r"^EP\s*(\d+)\s+(.+)$", re.IGNORECASE)
SOURCE_ENV = "PERSONWEBSITE_ARTICLE_SOURCE"


class ManifestError(ValueError):
    """构建或导入所需的批准清单不可用。"""


def ep_slug(stem: str) -> str | None:
    m = EP_PATTERN.match(stem.strip())
    if not m:
        return None
    num = int(m.group(1))
    title = m.group(2).strip()
    title_slug = re.sub(r"\s+", "", title)
    return f"ep-{num:03d}-{title_slug}".lower()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_manifest() -> dict:
    if not MANIFEST_PATH.is_file():
        raise ManifestError(
            "缺少 content/articles/manifest.json；拒绝按文件名猜测公开内容。"
        )
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(f"无法读取 manifest.json: {exc}") from exc
    if not isinstance(manifest, dict) or not isinstance(manifest.get("articles"), list):
        raise ManifestError("manifest.json 缺少 articles 列表")
    return manifest


def _parse_sources(source_dir: Path, exclude: set[str] | None = None) -> list[dict]:
    if not source_dir.is_dir():
        return []
    excluded = exclude or set()
    items = []
    for path in sorted(source_dir.glob("EP *.md")):
        if path.name in excluded:
            continue
        m = EP_PATTERN.match(path.stem)
        if not m:
            continue
        num = int(m.group(1))
        title = m.group(2).strip()
        slug = ep_slug(path.stem)
        if not slug or not title:
            continue
        items.append(
            {
                "path": path,
                "ep": num,
                "title": title,
                "slug": slug,
                "source_file": path.name,
            }
        )
    return items


def build_plan(source_dir: Path, exclude: list[str] | None = None) -> dict:
    """只读地比较 source_dir 与当前已批准清单，不写任何文件。

    exclude 只按源文件名精确匹配，只用于本次比较/导入，不改写、不删除源文件。
    """
    manifest = load_manifest()
    entries = manifest["articles"]
    conflicts: list[str] = []
    excluded_names = {name.strip() for name in (exclude or []) if name.strip()}
    by_ep: dict[int, dict] = {}
    manifest_slugs: set[str] = set()

    for entry in entries:
        ep = entry.get("ep")
        slug = entry.get("slug")
        if not isinstance(ep, int) or not isinstance(slug, str) or not slug:
            conflicts.append(f"manifest 条目缺少有效 ep/slug: {entry!r}")
            continue
        if ep in by_ep:
            conflicts.append(f"manifest 中编号重复: EP {ep:03d}")
        if slug in manifest_slugs:
            conflicts.append(f"manifest 中 slug 重复: {slug}")
        by_ep[ep] = entry
        manifest_slugs.add(slug)
        content_rel = entry.get("content_path")
        content_file = ROOT / content_rel if isinstance(content_rel, str) else None
        if content_file is None or not content_file.is_file():
            conflicts.append(f"站内已批准副本缺失: {slug}")
        elif entry.get("sha256") and _sha256(content_file) != entry.get("sha256"):
            conflicts.append(f"站内副本与 manifest 哈希不一致: {slug}")

    source_items = _parse_sources(source_dir, excluded_names)
    ignored = (
        sorted(p.name for p in source_dir.glob("EP *.md") if p.name in excluded_names)
        if source_dir.is_dir() else []
    )
    unmatched_excludes = sorted(excluded_names - set(ignored))
    if not source_items:
        conflicts.append(f"未找到可解析的 EP 文章: {source_dir}")

    by_source_ep: dict[int, list[dict]] = defaultdict(list)
    for item in source_items:
        by_source_ep[item["ep"]].append(item)

    items: list[dict] = []
    for ep, group in sorted(by_source_ep.items()):
        if len(group) > 1:
            names = "、".join(g["source_file"] for g in group)
            conflicts.append(f"重复编号 EP {ep:03d}: {names}")
            continue
        src = group[0]
        existing = by_ep.get(ep)
        if existing is None:
            if src["slug"] in manifest_slugs:
                conflicts.append(f"新文章 slug 与已有文章冲突: {src['slug']}")
                continue
            items.append(
                {
                    "status": "new",
                    "ep": ep,
                    "title": src["title"],
                    "slug": src["slug"],
                    "source": src,
                    "content_path": f"content/articles/{src['slug']}.md",
                }
            )
            continue

        slug = existing["slug"]
        content_file = ROOT / existing["content_path"]
        try:
            source_bytes = src["path"].read_bytes()
            content_bytes = content_file.read_bytes()
        except OSError as exc:
            conflicts.append(f"无法读取 EP {ep:03d}: {exc}")
            continue

        modified = source_bytes != content_bytes
        title_changed = existing.get("title") != src["title"]
        if modified or title_changed:
            items.append(
                {
                    "status": "modified",
                    "ep": ep,
                    "title": src["title"],
                    "slug": slug,
                    "source": src,
                    "content_path": existing["content_path"],
                    "modified": modified,
                    "title_changed": title_changed,
                    "old_title": existing.get("title", ""),
                }
            )

    missing = []
    for ep in sorted(by_ep):
        if ep not in by_source_ep:
            entry = by_ep[ep]
            missing.append(
                {
                    "status": "missing",
                    "ep": ep,
                    "title": entry.get("title", ""),
                    "slug": entry.get("slug", ""),
                }
            )

    return {
        "manifest": manifest,
        "entries": entries,
        "items": items,
        "missing": missing,
        "conflicts": conflicts,
        "ignored": ignored,
        "unmatched_excludes": unmatched_excludes,
    }


def format_plan(plan: dict) -> str:
    """把只读比较结果转成可读的预览文本。"""
    items = plan["items"]
    missing = plan["missing"]
    conflicts = plan["conflicts"]
    new_count = sum(1 for i in items if i["status"] == "new")
    edit_count = sum(1 for i in items if i["status"] == "modified")
    tie_count = sum(1 for i in items if i.get("title_changed"))

    lines = ["P5 文章导入预览（只读，不写文件）"]
    lines.append(f"已批准 {len(plan['entries'])} 篇；源候选中有变化 {len(items)} 篇。")
    for item in items:
        link = f"/articles/{item['slug']}/"
        if item["status"] == "new":
            lines.append(f"[新增] EP {item['ep']:03d} | {item['title']} | 链接: {link}")
        else:
            flags = []
            if item.get("modified"):
                flags.append("改稿")
            if item.get("title_changed"):
                flags.append("标题变化")
            suffix = ""
            if item.get("title_changed"):
                suffix = f"（标题: {item['old_title']} → {item['title']}）"
            lines.append(
                f"[{' + '.join(flags)}] EP {item['ep']:03d} | {item['title']}{suffix} | "
                f"旧链接不变: {link}"
            )
    for item in missing:
        lines.append(
            f"[缺失] EP {item['ep']:03d} | {item['title']} | 保留站内已批准副本，不自动下架"
        )
    for name in plan.get("ignored", []):
        lines.append(f"[忽略] {name}（不参与本次导入与冲突判断；源文件未动）")
    for name in plan.get("unmatched_excludes", []):
        lines.append(f"[忽略未命中] {name}（没有同名 EP 源文件）")
    for conflict in conflicts:
        lines.append(f"[冲突] {conflict}")
    lines.append(
        f"汇总: 新增 {new_count}，改写/标题变化 {edit_count}（其中标题变化 {tie_count}），"
        f"缺失 {len(missing)}，冲突 {len(conflicts)}，忽略 {len(plan.get('ignored', []))}"
    )
    lines.append("链接变化:")
    for item in items:
        link = f"/articles/{item['slug']}/"
        if item["status"] == "new":
            lines.append(f"  + {link}（新增）")
        elif item.get("title_changed"):
            lines.append(f"  = {link}（旧链接保留，标题变化不改 URL）")
    if not items:
        lines.append("  无")
    return "\n".join(lines)


def _resolve_source(raw: str | None) -> Path:
    value = raw or os.environ.get(SOURCE_ENV)
    if not value:
        raise ValueError(
            f"缺少 --source <路径>（也可设置环境变量 {SOURCE_ENV}）；路径可以是相对路径。"
        )
    return Path(value).expanduser()


def _approval_tokens(values: list[str]) -> list[str]:
    tokens: list[str] = []
    for value in values:
        tokens.extend(part.strip() for part in value.split(","))
    return [t for t in tokens if t]


def _approve_eps(plan: dict, tokens: list[str]) -> tuple[set[int], list[str]]:
    """把编号或 slug 解析为 ep；未知批准项直接返回错误。"""
    known: dict[str, int] = {}
    for entry in plan["entries"]:
        if isinstance(entry.get("ep"), int):
            known[str(entry["ep"])] = entry["ep"]
            known[f"{entry['ep']:03d}"] = entry["ep"]
            if entry.get("slug"):
                known[str(entry["slug"]).lower()] = entry["ep"]
    for item in plan["items"]:
        known[str(item["ep"])] = item["ep"]
        known[f"{item['ep']:03d}"] = item["ep"]
        known[str(item["slug"]).lower()] = item["ep"]

    approved: set[int] = set()
    unknown: list[str] = []
    for token in tokens:
        key = token.strip().lower()
        if key in known:
            approved.add(known[key])
        else:
            unknown.append(token)
    return approved, unknown


def cmd_preview(source_dir: Path, exclude: list[str] | None = None) -> int:
    plan = build_plan(source_dir, exclude)
    print(format_plan(plan))
    return 2 if plan["conflicts"] else 0


def cmd_import(source_dir: Path, approve: list[str], exclude: list[str] | None = None) -> int:
    plan = build_plan(source_dir, exclude)
    if plan["conflicts"]:
        print(format_plan(plan))
        print("[ERROR] 存在冲突，拒绝导入，未写入任何文件。", file=sys.stderr)
        return 2

    tokens = _approval_tokens(approve)
    if not tokens:
        print("[ERROR] 没有 --approve；请先运行 preview，再按篇明确批准。未写入。", file=sys.stderr)
        return 2
    approved, unknown = _approve_eps(plan, tokens)
    if unknown:
        print(f"[ERROR] 未知的批准项: {', '.join(unknown)}；未写入。", file=sys.stderr)
        return 2

    changed = {item["ep"]: item for item in plan["items"] if item["ep"] in approved}
    if not changed:
        print("[INFO] 没有已批准的变更；未写入。")
        return 0

    by_ep = {entry["ep"]: entry for entry in plan["entries"]}
    written: list[str] = []
    for ep, item in sorted(changed.items()):
        src: dict = item["source"]
        destinations = ROOT / item["content_path"]
        destinations.parent.mkdir(parents=True, exist_ok=True)
        destinations.write_bytes(src["path"].read_bytes())
        written.append(item["slug"])
        print(f"[OK] EP {ep:03d} {src['source_file']} -> {item['content_path']}")

        entry = by_ep.get(ep)
        if entry is None:
            entry = {
                "slug": item["slug"],
                "ep": ep,
                "title": item["title"],
                "display_title": f"EP {ep:03d} | {item['title']}",
                "source_file": src["source_file"],
                "content_path": item["content_path"],
            }
            plan["entries"].append(entry)
            by_ep[ep] = entry
        else:
            entry["title"] = item["title"]
            entry["display_title"] = f"EP {ep:03d} | {item['title']}"
            entry["source_file"] = src["source_file"]
        # 旧文章始终沿用原 slug；改标题只改显示标题，不改 URL。
        entry["sha256"] = _sha256(ROOT / entry["content_path"])

    for entry in plan["entries"]:
        content_file = ROOT / entry["content_path"]
        if content_file.is_file():
            entry["sha256"] = _sha256(content_file)

    entries = sorted(by_ep.values(), key=lambda x: (x["ep"], x["slug"]))
    manifest = {
        "schema_version": 2,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "articles": entries,
    }
    try:
        MANIFEST_PATH.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"[ERROR] 写入 manifest 失败: {exc}", file=sys.stderr)
        return 1
    print(f"[OK] 已导入 {len(written)} 篇；manifest 更新：{MANIFEST_PATH.name}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="预览并按篇批准导入 EP 文章；默认不再全量覆盖 content/articles。"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    preview_p = sub.add_parser("preview", help="只读预览新增、改稿、缺失、冲突与链接变化")
    preview_p.add_argument("--source", help="文章源目录（相对或绝对路径；也可用环境变量）")
    import_p = sub.add_parser("import", help="按明确批准导入文章")
    import_p.add_argument("--source", help="文章源目录（相对或绝对路径；也可用环境变量）")
    import_p.add_argument(
        "--approve",
        action="append",
        default=[],
        metavar="EP_OR_SLUG",
        help="明确批准导入的 ep 或 slug；可重复或逗号分隔",
    )
    for parser_obj in (preview_p, import_p):
        parser_obj.add_argument(
            "--exclude",
            action="append",
            default=[],
            metavar="FILENAME",
            help="明确忽略的源文件名（精确匹配 basename，可重复）；不改写或删除源文件",
        )
    args = parser.parse_args(argv)
    try:
        source_dir = _resolve_source(args.source)
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    if args.command == "preview":
        try:
            return cmd_preview(source_dir, args.exclude)
        except ManifestError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2

    try:
        return cmd_import(source_dir, args.approve, args.exclude)
    except ManifestError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"[ERROR] 导入失败: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
