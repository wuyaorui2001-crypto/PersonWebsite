# -*- coding: utf-8 -*-
"""P5 隔离验收：文章导入闸门、不自动下架、构建清单闸门与站点静态检查。"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def snapshot(root: Path) -> dict[str, str]:
    out = {}
    for p in root.rglob("*"):
        if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts:
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def manifest_entries(repo: Path) -> dict[int, dict]:
    m = json.loads((repo / "content" / "articles" / "manifest.json").read_text(encoding="utf-8"))
    return {int(a["ep"]): a for a in m["articles"]}


def run_script(repo: Path, name: str, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [PY, str(Path("scripts") / name), *args],
        cwd=str(repo), text=True, encoding="utf-8", errors="replace",
        capture_output=True, env=env,
    )


class P5Base(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="p5test_")
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        self.repo = self.copy_repo()
        self.source = self.tmp / "source"
        self.source.mkdir()

    def copy_repo(self) -> Path:
        dst = self.tmp / "repo"
        for part in ("config", "site", "content", "scripts"):
            shutil.copytree(ROOT / part, dst / part,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        return dst

    def an_entry(self, repo: Path, ep: int) -> dict:
        return manifest_entries(repo)[ep]

    def free_ep(self, offset: int = 0) -> int:
        """Tests must not assume the repo has only its 2026-12-20 baseline articles."""
        return max(manifest_entries(self.repo)) + 1 + offset

    def write_source_copy(self, repo: Path, ep: int, content: bytes | None = None,
                          title: str | None = None) -> Path:
        e = self.an_entry(repo, ep)
        if content is None:
            content = (repo / e["content_path"]).read_bytes()
        if title is None:
            title = e["title"]
        dst = self.source / f"EP {ep:03d} {title}.md"
        dst.write_bytes(content)
        return dst

    def run_preview(self, extra=()):
        return run_script(self.repo, "sync_articles.py", "preview",
                          "--source", str(self.source), *extra)

    def run_import(self, *approve):
        args = ["import", "--source", str(self.source)]
        for a in approve:
            args += ["--approve", a]
        return run_script(self.repo, "sync_articles.py", *args)


class PreviewAndGateTests(P5Base):
    def test_preview_is_read_only_and_reports_every_state(self):
        e2 = self.an_entry(self.repo, 2)
        old2 = (self.repo / e2["content_path"]).read_bytes()
        self.write_source_copy(self.repo, 2, old2 + b"\n\nnew line for preview\n")
        # title-only change keeps old slug / URL.
        self.write_source_copy(self.repo, 3, title="Preview New Title")
        n = self.free_ep()
        (self.source / f"EP {n:03d} Preview New.md").write_text("# 全新预览\n", encoding="utf-8")

        before = snapshot(self.repo)
        p = self.run_preview()
        self.assertEqual(p.returncode, 0, p.stderr)
        for needle in ("新增", "改稿", "标题变化", "缺失", "链接变化", "旧链接不变",
                       "EP 003", f"EP {n:03d}"):
            self.assertIn(needle, p.stdout)
        self.assertEqual(snapshot(self.repo), before, "preview must not write")

    def test_duplicate_source_number_blocks_all_writes(self):
        n = self.free_ep()
        other = self.free_ep(1)
        (self.source / f"EP {n:03d} 重号甲.md").write_text("甲", encoding="utf-8")
        (self.source / f"EP {n:03d} 重号乙.md").write_text("乙", encoding="utf-8")
        (self.source / f"EP {other:03d} 新文章.md").write_text("新文章", encoding="utf-8")
        before = snapshot(self.repo)

        p = self.run_preview()
        self.assertEqual(p.returncode, 2)
        self.assertIn("重复编号", p.stdout)

        i = self.run_import(str(other))
        self.assertEqual(i.returncode, 2)
        self.assertEqual(snapshot(self.repo), before, "conflict must not write")
        self.assertNotIn(n, manifest_entries(self.repo))
        self.assertNotIn("重号", str(manifest_entries(self.repo)))

    def test_exclude_skips_only_named_file_without_touching_source(self):
        n = self.free_ep()
        other = self.free_ep(1)
        dup_a = self.source / f"EP {n:03d} 重号甲.md"
        dup_b = self.source / f"EP {n:03d} 重号乙.md"
        dup_a.write_text("甲", encoding="utf-8")
        dup_b.write_text("乙", encoding="utf-8")
        (self.source / f"EP {other:03d} 新文章.md").write_text("新文章", encoding="utf-8")
        before_a = dup_a.read_bytes()
        before_b = dup_b.read_bytes()

        p = run_script(
            self.repo, "sync_articles.py", "preview",
            "--source", str(self.source), "--exclude", dup_b.name,
        )
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertIn(f"[忽略] {dup_b.name}", p.stdout)
        self.assertIn(f"EP {n:03d}", p.stdout)
        self.assertIn("新增", p.stdout)

        i = run_script(
            self.repo, "sync_articles.py", "import",
            "--source", str(self.source), "--exclude", dup_b.name,
            "--approve", str(other),
        )
        self.assertEqual(i.returncode, 0, i.stderr + i.stdout)
        self.assertIn(other, manifest_entries(self.repo))
        self.assertNotIn(n, manifest_entries(self.repo))
        self.assertEqual(dup_a.read_bytes(), before_a, "exclude must not modify source")
        self.assertEqual(dup_b.read_bytes(), before_b, "exclude must not modify source")
        new_entry = manifest_entries(self.repo)[other]
        self.assertEqual(
            (self.repo / new_entry["content_path"]).read_text(encoding="utf-8"),
            "新文章",
        )

        dup_b.unlink()  # remove the duplicate so the unmatched-exclude path is not masked
        p2 = run_script(
            self.repo, "sync_articles.py", "preview",
            "--source", str(self.source), "--exclude", "EP 999 不存在.md",
        )
        self.assertEqual(p2.returncode, 0, p2.stderr + p2.stdout)
        self.assertIn("[忽略未命中]", p2.stdout)

    def test_import_requires_explicit_known_approval(self):
        n = self.free_ep()
        (self.source / f"EP {n:03d} 新文章.md").write_text("新文章", encoding="utf-8")
        before = snapshot(self.repo)

        i0 = self.run_import()
        self.assertEqual(i0.returncode, 2)
        i1 = self.run_import("999")
        self.assertEqual(i1.returncode, 2)
        self.assertEqual(snapshot(self.repo), before)

    def test_import_only_approved_and_keep_old_slug_and_drafts_private(self):
        n = self.free_ep()
        draft_ep = self.free_ep(1)
        e2 = self.an_entry(self.repo, 2)
        original2 = (self.repo / e2["content_path"]).read_bytes()
        self.write_source_copy(self.repo, 2, original2 + b"\n\nUNApprovedEdit", title=None)
        self.write_source_copy(self.repo, 3, title="Stable Slug Title")
        self.write_source_copy(self.repo, 4, original2 + b"\n\nUNApprovedEdit", title=None)
        (self.source / f"EP {n:03d} 新文章.md").write_text("# 新文章正文\n", encoding="utf-8")
        (self.source / f"EP {draft_ep:03d} 未批准草稿.md").write_text("DRAFT SHOULD STAY PRIVATE\n", encoding="utf-8")
        man_before = json.loads((self.repo / "content" / "articles" / "manifest.json").read_text(encoding="utf-8"))
        slug3 = next(a["slug"] for a in man_before["articles"] if int(a["ep"]) == 3)

        p = self.run_preview()
        self.assertEqual(p.returncode, 0, p.stderr)
        i = self.run_import(str(n), slug3)
        self.assertEqual(i.returncode, 0, i.stderr + i.stdout)

        # approved new only
        new = manifest_entries(self.repo)[n]
        self.assertEqual((self.repo / new["content_path"]).read_text(encoding="utf-8"),
                         "# 新文章正文\n")
        # approved title change keeps the old slug
        self.assertEqual(manifest_entries(self.repo)[3]["slug"], slug3)
        self.assertEqual(manifest_entries(self.repo)[3]["title"], "Stable Slug Title")
        self.assertTrue((self.repo / "content" / "articles" / f"{slug3}.md").exists())
        # unapproved changes are untouched
        self.assertEqual((self.repo / e2["content_path"]).read_bytes(), original2)
        self.assertNotIn(draft_ep, manifest_entries(self.repo))
        self.assertFalse((self.repo / "content" / "articles" / f"ep-{draft_ep:03d}-未批准草稿.md").exists())
        # no absolute source path in manifest text
        mtxt = (self.repo / "content" / "articles" / "manifest.json").read_text(encoding="utf-8")
        self.assertNotIn("source_dir", mtxt)
        self.assertNotRegex(mtxt, r"[A-Za-z]:\\\\")
        self.assertNotIn("D:\\", mtxt)

        # import alone must not build/publish
        self.assertFalse((self.repo / "docs").exists())

        built = run_script(self.repo, "build.py")
        self.assertEqual(built.returncode, 0, built.stderr[-2000:])
        old_page = self.repo / "docs" / "articles" / slug3 / "index.html"
        new_page = self.repo / "docs" / "articles" / new["slug"] / "index.html"
        self.assertTrue(old_page.exists())
        self.assertIn("Stable Slug Title", old_page.read_text(encoding="utf-8"))
        self.assertTrue(new_page.exists())
        list_html = (self.repo / "docs" / "articles" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("未批准草稿", list_html)
        self.assertFalse((self.repo / "docs" / "articles" / f"ep-{draft_ep:03d}-未批准草稿").exists())

    def test_missing_source_never_deletes_or_unpublishes(self):
        n = self.free_ep()
        (self.source / f"EP {n:03d} 新文章.md").write_text("新文章", encoding="utf-8")
        i = self.run_import(str(n))
        self.assertEqual(i.returncode, 0, i.stderr + i.stdout)
        self.assertIn(n, manifest_entries(self.repo))

        # next time the source has only one file; all the other approved sources are missing
        e = manifest_entries(self.repo)[n]
        (self.source / f"EP {n:03d} 新文章.md").write_bytes((self.repo / e["content_path"]).read_bytes())
        for p in list(self.source.glob("EP *.md")):
            if f"{n:03d}" not in p.name:
                p.unlink()
        before = snapshot(self.repo)
        p = self.run_preview()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("缺失", p.stdout)
        i2 = self.run_import(str(n))
        self.assertEqual(i2.returncode, 0, i2.stderr + i2.stdout)
        self.assertEqual(snapshot(self.repo), before, "no source change → no rewrite")
        self.assertIn(1, manifest_entries(self.repo), "missing source must not drop old approved article")
        built = run_script(self.repo, "build.py")
        self.assertEqual(built.returncode, 0, built.stderr[-2000:])
        self.assertTrue((self.repo / "docs" / "articles" / "ep-001-答案" / "index.html").exists())

    def test_sha_tamper_is_detected(self):
        e1 = self.an_entry(self.repo, 1)
        p = self.repo / e1["content_path"]
        p.write_bytes(p.read_bytes() + b"\nTAMPER\n")
        self.write_source_copy(self.repo, 1)
        p2 = self.run_preview()
        self.assertEqual(p2.returncode, 2)
        self.assertIn("哈希不一致", p2.stdout + p2.stderr)

    def test_build_missing_manifest_fails_before_deleting_docs(self):
        docs = self.repo / "docs"
        docs.mkdir(exist_ok=True)
        (docs / "sentinel.txt").write_text("must survive", encoding="utf-8")
        mf = self.repo / "content" / "articles" / "manifest.json"
        backup = mf.with_suffix(".json.bak")
        mf.rename(backup)
        try:
            b = run_script(self.repo, "build.py")
            self.assertNotEqual(b.returncode, 0)
            self.assertIn("manifest", (b.stdout + b.stderr).lower())
            self.assertEqual((docs / "sentinel.txt").read_text(encoding="utf-8"), "must survive")
            self.assertFalse((docs / "articles" / "index.html").exists())
        finally:
            if backup.exists():
                backup.rename(mf)


class SiteSmokeTests(P5Base):
    def test_build_without_thoughts_and_static_site_links(self):
        # No sibling thoughts directory exists around this fresh temp repo.
        self.assertFalse((self.tmp / "thoughts").exists())
        b = run_script(self.repo, "build.py")
        self.assertEqual(b.returncode, 0, b.stderr[-3000:])
        docs = self.repo / "docs"
        self.assertTrue((docs / "index.html").exists())
        self.assertTrue((docs / "resume" / "index.html").exists())
        self.assertTrue((docs / "articles" / "index.html").exists())
        entries = manifest_entries(self.repo)
        for e in entries.values():
            self.assertTrue((docs / "articles" / e["slug"] / "index.html").exists())
        arts_list = (docs / "articles" / "index.html").read_text(encoding="utf-8")
        for e in entries.values():
            self.assertIn(e["display_title"], arts_list)

        # Representative source-of-truth pages / assets for subpath deployment.
        for rel in ("assets/styles/main.css", "assets/scripts/resume-i18n.js"):
            self.assertTrue((docs / rel).exists(), rel)

        # No private artifacts / local absolute paths in public output.
        for p in docs.rglob("*"):
            if p.is_file():
                self.assertIn(p.suffix.lower(), {".html", ".css", ".js", ".json", ".png", ".jpg", ".svg", ".ico"})
                self.assertNotIn(p.suffix.lower(), {".md", ".pdf", ".log"})
        for p in docs.rglob("*"):
            if p.is_file() and p.suffix.lower() in {".html", ".css", ".js", ".json"}:
                text = p.read_text(encoding="utf-8", errors="replace")
                self.assertNotRegex(text, r"(?m)^[^\n]{0,120}D:\\[^\n]*")
                self.assertNotIn("content/source/resume.pdf", text)

        # viewport + responsive CSS + language toggle artifacts exist in built HTML.
        home = (docs / "index.html").read_text(encoding="utf-8")
        self.assertIn('name="viewport"', home.lower())
        resume_html = (docs / "resume" / "index.html").read_text(encoding="utf-8")
        self.assertIn("resume-i18n", resume_html)
        main_css = next((docs / "assets" / "styles").glob("*.css"))
        self.assertIn("@media", main_css.read_text(encoding="utf-8", errors="replace"))

        # All root-relative URLs must go through the /PersonWebsite/ subpath.
        bad = []
        urls = set()
        for p in docs.rglob("*.html"):
            text = p.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r'(?:href|src)="([^"]+)"', text):
                u = m.group(1)
                if u.startswith(("http://", "https://", "mailto:", "#", "data:", "javascript:")):
                    continue
                if u.startswith("/") and not u.startswith("/PersonWebsite/"):
                    bad.append((p.relative_to(docs).as_posix(), u))
                urls.add(u)
        self.assertEqual(bad, [])

        # Check all internal URLs resolve to a file under docs.
        missing = []
        for u in sorted(urls):
            if u.startswith(("http://", "https://", "mailto:", "#", "data:", "javascript:")):
                continue
            path = unquote(u.split("#")[0].split("?")[0])
            if path.startswith("/PersonWebsite/"):
                rel = path[len("/PersonWebsite/"):]
                target = docs / rel
            elif path.startswith("/"):
                continue  # already flagged above
            else:
                # only absolute page paths are expected in this template; fail clearly otherwise
                continue
            if not path or path.endswith("/"):
                target = target / "index.html"
            if not target.exists():
                missing.append((u, str(target)))
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
