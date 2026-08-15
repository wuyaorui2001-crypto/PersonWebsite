#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""模拟 ~2000 篇文章的构建压测：合成临时 EP 元数据 + 抽样全文，测 sync 规模与 build 耗时。"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARTICLES_DIR = ROOT / "content" / "articles"
MANIFEST_PATH = ARTICLES_DIR / "manifest.json"
BENCH_DIR = ROOT / ".bench_articles"
DOCS_DIR = ROOT / "docs"


def write_fake_articles(n: int, sample_full: int) -> list[dict]:
    """在 .bench_articles/ 写 n 篇假文章；前 sample_full 篇写较长正文，其余短 stub。"""
    if BENCH_DIR.exists():
        shutil.rmtree(BENCH_DIR)
    BENCH_DIR.mkdir(parents=True)
    entries: list[dict] = []
    body_long = ("这是压测占位段落。" * 40) + "\n\n"
    for i in range(1, n + 1):
        slug = f"ep-{i:03d}-bench"
        title = f"压测{i:03d}"
        path = BENCH_DIR / f"{slug}.md"
        if i <= sample_full:
            path.write_text(
                f"# EP {i:03d} | {title}\n\n{body_long * 3}",
                encoding="utf-8",
            )
        else:
            path.write_text(f"# EP {i:03d} | {title}\n\nstub\n", encoding="utf-8")
        entries.append(
            {
                "slug": slug,
                "ep": i,
                "title": title,
                "display_title": f"EP {i:03d} | {title}",
                "source_file": path.name,
                "content_path": str(path.relative_to(ROOT)).replace("\\", "/"),
            }
        )
    return entries


def dir_size_mb(path: Path) -> float:
    if not path.is_dir():
        return 0.0
    total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    return total / (1024 * 1024)


def main() -> int:
    parser = argparse.ArgumentParser(description="PersonWebsite ~2000 篇构建压测")
    parser.add_argument("-n", "--count", type=int, default=2000, help="模拟文章数")
    parser.add_argument(
        "--sample-full",
        type=int,
        default=50,
        help="含较长正文的篇数（其余为短 stub，避免磁盘暴涨）",
    )
    parser.add_argument(
        "--keep",
        action="store_true",
        help="保留 .bench_articles/ 与临时 manifest（默认测完清理）",
    )
    args = parser.parse_args()

    real_manifest = None
    if MANIFEST_PATH.is_file():
        real_manifest = MANIFEST_PATH.read_text(encoding="utf-8")

    print(f"[INFO] 合成 {args.count} 篇假文章（全文样本 {args.sample_full}）…")
    t0 = time.perf_counter()
    entries = write_fake_articles(args.count, args.sample_full)
    synth_s = time.perf_counter() - t0
    print(f"[OK] 合成耗时 {synth_s:.2f}s → {BENCH_DIR}")

    # 将假文章拷入 content/articles 并写 manifest（备份后恢复）
    backup_files: list[tuple[Path, bytes | None]] = []
    ARTICLES_DIR.mkdir(parents=True, exist_ok=True)
    for p in BENCH_DIR.glob("ep-*-bench.md"):
        dest = ARTICLES_DIR / p.name
        backup_files.append((dest, dest.read_bytes() if dest.is_file() else None))
        shutil.copy2(p, dest)

    manifest = {
        "synced_at": "benchmark",
        "source_dir": str(BENCH_DIR),
        "articles": entries,
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("[INFO] 运行 build.py …")
    t1 = time.perf_counter()
    import subprocess

    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build.py")],
        cwd=ROOT,
        capture_output=True,
    )
    build_s = time.perf_counter() - t1
    out = (r.stdout or b"").decode("utf-8", errors="replace")
    err = (r.stderr or b"").decode("utf-8", errors="replace")
    if out.strip():
        sys.stdout.buffer.write(out.encode("utf-8", errors="replace") + b"\n")
    if r.returncode != 0:
        if err.strip():
            sys.stdout.buffer.write(err.encode("utf-8", errors="replace") + b"\n")
        print("[ERROR] build 失败")
    else:
        docs_mb = dir_size_mb(DOCS_DIR)
        article_pages = len(list((DOCS_DIR / "articles").glob("ep-*/index.html")))
        print(f"[OK] build 耗时 {build_s:.2f}s")
        print(f"[OK] docs/ 约 {docs_mb:.1f} MB；文章详情页 {article_pages} 个")
        if build_s > 600:
            print("[WARN] 超过 CI 目标 10 分钟，考虑增量构建或 v2 客户端详情")

    # 恢复
    for dest, data in backup_files:
        if data is None:
            dest.unlink(missing_ok=True)
        else:
            dest.write_bytes(data)
    # 删除仅由压测写入的 bench 文件
    for p in ARTICLES_DIR.glob("ep-*-bench.md"):
        p.unlink(missing_ok=True)

    if real_manifest is not None:
        MANIFEST_PATH.write_text(real_manifest, encoding="utf-8")
    elif MANIFEST_PATH.is_file():
        # 无备份时重建真实 sync 更稳妥：提示用户
        print("[WARN] 原 manifest 无备份；请运行 python scripts/sync_articles.py")

    if not args.keep and BENCH_DIR.exists():
        shutil.rmtree(BENCH_DIR)

    # 压测会污染 docs/，恢复真实站点
    print("[INFO] 用真实 content 重建 docs/ …")
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build.py")],
        cwd=ROOT,
        check=False,
    )
    print("[OK] 压测结束；docs/ 已按当前 content 重建")
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
