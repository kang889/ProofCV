"""Local self-check for the ProofCV release assets (no paid calls, no network).

Input:  a git ref (default HEAD) and the three built assets in an output dir.
Action: assert ProofCV-guided.md bytes == ``<ref>:skills/proofcv/SKILL.md``,
        that proofcv-skill.zip holds ``proofcv/SKILL.md``, that proofcv-agent.zip
        holds the runnable markers and no secrets, and that SKILL.md has a valid
        frontmatter name/description and a body under 500 lines.
Output: exit code 0 and an "OK" line when every assertion holds, else raises.

Run after scripts/build_release_assets.ps1:
    python scripts/test_release_assets.py --out .private/release --ref <sha-or-HEAD>

``--ref`` must be a committed ref that contains skills/proofcv/SKILL.md. When the
file is not yet committed, pass the throwaway ref printed by ``git stash create``.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# Path fragments that must never appear in the agent archive. Note: the
# source package src/proofcv/export/ is code, not candidate exports, and
# .env.example is an allowed placeholder; both are handled explicitly below.
FORBIDDEN_FRAGMENTS = (
    ".private/", ".venv/", ".sqlite", ".db-wal", ".db-shm",
    "/logs/", "/traces/", "/sessions/", "/outputs/", "secrets.toml",
    ".playwright-cli", "graphify-out/",
)
FORBIDDEN_SUFFIXES = (".pdf", ".docx", ".pem", ".p12", ".pfx", ".key",
                      ".sqlite3", ".db")


def git_bytes(ref: str, path: str) -> bytes:
    """Input: ref, repo-relative path | Action: read committed bytes | Output: bytes."""
    return subprocess.run(
        ["git", "show", f"{ref}:{path}"],
        cwd=REPO, check=True, stdout=subprocess.PIPE,
    ).stdout


def check_guided(out: Path, ref: str) -> None:
    guided = (out / "ProofCV-guided.md").read_bytes()
    canonical = git_bytes(ref, "skills/proofcv/SKILL.md")
    assert guided == canonical, "ProofCV-guided.md bytes != canonical SKILL.md at ref"


def check_skill_zip(out: Path) -> None:
    with zipfile.ZipFile(out / "proofcv-skill.zip") as zf:
        names = set(zf.namelist())
    assert "proofcv/SKILL.md" in names, f"proofcv/SKILL.md missing, saw {sorted(names)}"


def check_agent_zip(out: Path) -> None:
    with zipfile.ZipFile(out / "proofcv-agent.zip") as zf:
        names = zf.namelist()
    required = [
        "ProofCV/pyproject.toml", "ProofCV/uv.lock", "ProofCV/.env.example",
        "ProofCV/src/proofcv/ui/app.py", "ProofCV/skills/proofcv/SKILL.md",
    ]
    for item in required:
        assert item in names, f"agent zip missing {item}"
    # export/ is the source package (code); candidate exports would be .docx/.pdf.
    bad = [n for n in names for frag in FORBIDDEN_FRAGMENTS if frag in n]
    bad += [n for n in names if n.endswith(FORBIDDEN_SUFFIXES)]
    # A bare .env (secret) is forbidden; .env.example is allowed.
    bad += [n for n in names if n.rsplit("/", 1)[-1] == ".env"]
    assert not bad, f"agent zip contains forbidden entries: {sorted(set(bad))}"


def check_frontmatter(ref: str) -> None:
    text = git_bytes(ref, "skills/proofcv/SKILL.md").decode("utf-8")
    lines = text.splitlines()
    assert lines[0].strip() == "---", "SKILL.md must open with YAML frontmatter"
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    fm = {k.strip(): v.strip() for k, _, v in
          (ln.partition(":") for ln in lines[1:end]) if k.strip()}
    assert fm.get("name") == "proofcv", f"name must be 'proofcv', got {fm.get('name')!r}"
    assert len(fm.get("description", "")) >= 20, "description missing or too short"
    body = len(lines) - (end + 1)
    assert body < 500, f"body is {body} lines, must be < 500"
    print(f"  frontmatter OK (name=proofcv, description {len(fm['description'])} chars, "
          f"body {body} lines)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / ".private" / "release"))
    ap.add_argument("--ref", default="HEAD")
    args = ap.parse_args()
    out = Path(args.out)

    check_guided(out, args.ref)
    check_skill_zip(out)
    check_agent_zip(out)
    check_frontmatter(args.ref)
    print("OK  release assets self-check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
