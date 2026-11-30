"""Repo-local pre-push constraint verifier for NotebookLM-lite."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MAX_FILE_BYTES = 5 * 1024 * 1024

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Google/Gemini API key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("Anthropic API key", re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}")),
    ("OpenAI API key", re.compile(r"sk-proj-[A-Za-z0-9_-]{20,}")),
)

TS_ANY_PATTERN = re.compile(r"\b(?:as\s+any|:\s*any\b|<any>)")


def _run(cmd: list[str], cwd: Path = REPO_ROOT, env: dict[str, str] | None = None) -> None:
    print(f"\n[pre-push] Running: {' '.join(cmd)} (cwd={cwd.name})")
    result = subprocess.run(cmd, cwd=str(cwd), env=env)
    if result.returncode != 0:
        raise SystemExit(f"[pre-push] FAILED ({result.returncode}): {' '.join(cmd)}")


def check_repo_hygiene_and_secrets() -> None:
    print("[pre-push] Checking tracked files for secrets, forbidden paths, and size limits...")
    tracked = subprocess.check_output(
        ["git", "ls-files"],
        cwd=str(REPO_ROOT),
        text=True,
    ).splitlines()

    errors: list[str] = []
    for rel in tracked:
        norm = rel.replace("\\", "/")
        if norm == ".env" or (norm.startswith(".env.") and norm != ".env.example"):
            errors.append(f"Forbidden env file tracked in git: {norm}")
        if norm.startswith("JOB/"):
            errors.append(f"Personal JOB artifact tracked in git: {norm}")
        if norm.startswith("storage/") and not norm.endswith(".gitkeep"):
            errors.append(f"Runtime storage file tracked in git: {norm}")

        file_path = REPO_ROOT / rel
        if not file_path.is_file():
            continue
        size = file_path.stat().st_size
        if size > MAX_FILE_BYTES:
            errors.append(f"Tracked file exceeds 5 MB ({size} bytes): {norm}")
        if size < 2 * 1024 * 1024:
            try:
                content = file_path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for label, pat in SECRET_PATTERNS:
                if pat.search(content):
                    errors.append(f"Potential {label} found in {norm}")

    if errors:
        for err in errors:
            print(f"[pre-push] ERROR: {err}")
        raise SystemExit(1)


def check_typescript_no_any() -> None:
    src_root = REPO_ROOT / "frontend" / "src"
    violations: list[str] = []
    for path in src_root.rglob("*"):
        if path.suffix in {".ts", ".tsx"} and "test" not in path.parts:
            text = path.read_text(encoding="utf-8")
            for idx, line in enumerate(text.splitlines(), 1):
                if TS_ANY_PATTERN.search(line):
                    violations.append(f"{path.relative_to(REPO_ROOT)}:{idx}: {line.strip()}")
    if violations:
        print("[pre-push] ERROR: Explicit 'any' found in frontend production code:")
        for v in violations:
            print(f"  {v}")
        raise SystemExit(1)


def check_alembic_fresh_db() -> None:
    alembic_exe = REPO_ROOT / ".venv" / ("Scripts/alembic.exe" if os.name == "nt" else "bin/alembic")
    alembic_cmd = [str(alembic_exe)] if alembic_exe.exists() else [sys.executable, "-m", "alembic"]

    tmp_dir = Path(tempfile.mkdtemp(prefix="nlm_alembic_prepush_"))
    try:
        db_path = tmp_dir / "check.db"
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
        _run([*alembic_cmd, "upgrade", "head"], env=env)
        _run([*alembic_cmd, "downgrade", "base"], env=env)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def check_extension() -> None:
    manifest_path = REPO_ROOT / "extension" / "manifest.json"
    json.loads(manifest_path.read_text(encoding="utf-8"))
    if shutil.which("node"):
        _run(["node", "--check", "extension/popup/popup.js"])


def main() -> None:
    check_repo_hygiene_and_secrets()
    check_typescript_no_any()

    ruff_exe = REPO_ROOT / ".venv" / ("Scripts/ruff.exe" if os.name == "nt" else "bin/ruff")
    ruff_cmd = [str(ruff_exe)] if ruff_exe.exists() else [sys.executable, "-m", "ruff"]
    _run([*ruff_cmd, "check", "."])

    _run([sys.executable, "-m", "pytest", "-q"])
    check_alembic_fresh_db()

    frontend_dir = REPO_ROOT / "frontend"
    npm_exe = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if npm_exe and (frontend_dir / "node_modules").exists():
        _run([npm_exe, "run", "typecheck"], cwd=frontend_dir)
        _run([npm_exe, "test"], cwd=frontend_dir)
        _run([npm_exe, "run", "build"], cwd=frontend_dir)

    check_extension()

    if shutil.which("docker"):
        _run(["docker", "compose", "config", "--quiet"])

    print("\n[pre-push] All NotebookLM-lite push constraints passed.")


if __name__ == "__main__":
    main()
