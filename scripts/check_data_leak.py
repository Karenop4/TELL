"""Local and CI security guard: verifies no prohibited GRID data, CSVs, secrets, or unsafe calls."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PROHIBITED_TRACKED_RE = re.compile(
    r"(\.(zst|jsonl|parquet|sqlite|duckdb|csv)$"
    r"|stl-hackathon-2026-grid-starter"
    r"|^(meta|val|lol|val-ability-supplements|data/aggregate|\.tell_cache|web/public/data/aggregate)/)",
    re.IGNORECASE,
)

PROHIBITED_DIST_EXTS = {".zst", ".jsonl", ".parquet", ".sqlite", ".duckdb", ".csv"}

UNSAFE_PATTERNS_RE = re.compile(
    r"(dangerouslySetInnerHTML|\beval\s*\(|\bimport\s+pickle\b|\bfrom\s+pickle\b|shell\s*=\s*True)"
)

SECRET_PATTERNS_RE = re.compile(
    r"(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{20,}"
    r"|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY)"
)


def check_git_tracked() -> list[str]:
    """Fail if any prohibited GRID file or CSV is tracked in git."""
    if not (ROOT / ".git").exists():
        return []
    git_bin = shutil.which("git")
    if git_bin is None:
        return []
    proc = subprocess.run(  # noqa: S603
        [git_bin, "ls-files"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    violations: list[str] = []
    for rel in proc.stdout.splitlines():
        if PROHIBITED_TRACKED_RE.search(rel):
            violations.append(f"Prohibited tracked file in git: {rel}")
    return violations


def check_web_dist() -> list[str]:
    """Fail if prohibited raw data, CSVs, or aggregate staging appear inside web/dist."""
    dist = ROOT / "web" / "dist"
    if not dist.exists():
        return []
    violations: list[str] = []
    if (dist / "data" / "aggregate").exists():
        violations.append("Prohibited directory inside web/dist/: data/aggregate/")
    for path in dist.rglob("*"):
        if path.is_file() and path.suffix.lower() in PROHIBITED_DIST_EXTS:
            violations.append(f"Prohibited file inside web/dist/: {path.relative_to(ROOT)}")
    return violations


def check_source_patterns() -> list[str]:
    """Fail if banned unsafe execution patterns or secret tokens exist in source/docs."""
    violations: list[str] = []
    code_roots = [ROOT / "pipeline", ROOT / "web" / "src"]
    for base in code_roots:
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for lineno, line in enumerate(text.splitlines(), start=1):
                if UNSAFE_PATTERNS_RE.search(line):
                    rel_path = path.relative_to(ROOT)
                    violations.append(
                        f"Banned unsafe pattern in {rel_path}:{lineno}: {line.strip()}"
                    )

    secret_roots = [
        ROOT / "pipeline",
        ROOT / "web" / "src",
        ROOT / "contracts",
        ROOT / "docs",
        ROOT / "scripts",
    ]
    for base in secret_roots:
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for lineno, line in enumerate(text.splitlines(), start=1):
                if SECRET_PATTERNS_RE.search(line):
                    violations.append(f"Potential secret in {path.relative_to(ROOT)}:{lineno}")
    return violations


def main() -> int:
    """Run all security and data-leak checks."""
    violations = [
        *check_git_tracked(),
        *check_web_dist(),
        *check_source_patterns(),
    ]
    if violations:
        for item in violations:
            print(f"ERROR: {item}", file=sys.stderr)
        return 1
    print("Security & data-leak check passed (0 violations).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
