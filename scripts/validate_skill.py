#!/usr/bin/env python3
"""Validate the CyberDataFeed agent skill structure, links, and public hygiene."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "cyberdatafeed"
SKILL_MD = SKILL_DIR / "SKILL.md"
REFS_DIR = SKILL_DIR / "references"

FORBIDDEN_PATTERNS = [
    (re.compile(r"/internal/"), "internal API endpoint"),
    (re.compile(r"cdf_live_[A-Za-z0-9_-]{8,}"), "live API key"),
    (re.compile(r"whsec_[A-Za-z0-9+/=]{12,}"), "webhook secret"),
    (re.compile(r"sk_(?:live|test)_[A-Za-z0-9]{12,}"), "Stripe key"),
]


def fail(errors: list[str]) -> int:
    for err in errors:
        print(f"ERROR: {err}", file=sys.stderr)
    return 1


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.DOTALL)
    if not match:
        raise ValueError("SKILL.md must begin with YAML frontmatter delimited by ---")
    raw_fm, body = match.group(1), match.group(2)
    fields: dict[str, str] = {}
    for line in raw_fm.splitlines():
        if not line.strip():
            continue
        if ":" not in line:
            raise ValueError(f"Invalid frontmatter line: {line!r}")
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip()
    return fields, body


def main() -> int:
    errors: list[str] = []

    if not SKILL_MD.is_file():
        return fail([f"Missing {SKILL_MD}"])

    skill_text = SKILL_MD.read_text(encoding="utf-8")
    lines = skill_text.splitlines()
    if len(lines) > 250:
        errors.append(f"SKILL.md is {len(lines)} lines; keep it concise (<= 250 lines)")

    try:
        fm, body = parse_frontmatter(skill_text)
    except ValueError as exc:
        return fail([str(exc)])

    if fm.get("name") != "cyberdatafeed":
        errors.append(f"Frontmatter name must be 'cyberdatafeed', got {fm.get('name')!r}")

    desc = fm.get("description", "")
    if not desc.startswith("Use when "):
        errors.append("Frontmatter description must start with 'Use when '")
    if len(desc) > 500:
        errors.append(f"Frontmatter description is {len(desc)} chars; keep under 500")
    if len(fm.get("name", "")) + len(desc) > 1024:
        errors.append("Frontmatter exceeds 1024-character limit")

    # Verify all markdown links in SKILL.md point to existing one-level-deep files.
    linked_refs: set[Path] = set()
    for target in re.findall(r"\]\(([^)]+)\)", body):
        if target.startswith(("http://", "https://", "#")):
            continue
        resolved = (SKILL_DIR / target).resolve()
        if not resolved.is_file():
            errors.append(f"Broken link in SKILL.md: {target}")
            continue
        if resolved.parent != REFS_DIR.resolve():
            errors.append(f"Reference link must be one level deep in references/: {target}")
        linked_refs.add(resolved)

    actual_refs = set(p.resolve() for p in REFS_DIR.glob("*.md"))
    for unlinked in sorted(actual_refs - linked_refs):
        errors.append(f"Reference file not linked from SKILL.md: {unlinked.name}")

    # References over 100 lines must include a Contents section; no nested reference links.
    for ref in sorted(actual_refs):
        ref_text = ref.read_text(encoding="utf-8")
        ref_lines = ref_text.splitlines()
        if len(ref_lines) > 100 and "## Contents" not in ref_text:
            errors.append(f"{ref.name} is {len(ref_lines)} lines and missing '## Contents'")
        for target in re.findall(r"\]\(([^)]+)\)", ref_text):
            if target.endswith(".md"):
                errors.append(f"{ref.name} links to another Markdown file ({target}); keep references one level deep")

    # Check every text file in the repo for forbidden private patterns.
    for path in ROOT.rglob("*"):
        if ".git" in path.parts or not path.is_file():
            continue
        if path.suffix in {".png", ".jpg", ".jpeg", ".webp", ".ico", ".pdf"}:
            continue
        if path.resolve() == Path(__file__).resolve():
            continue
        content = path.read_text(encoding="utf-8", errors="ignore")
        for pattern, label in FORBIDDEN_PATTERNS:
            if pattern.search(content):
                errors.append(f"Forbidden {label} found in {path.relative_to(ROOT)}")

    if errors:
        return fail(errors)

    print(
        f"OK: SKILL.md ({len(lines)} lines, {len(skill_text.split())} words) + "
        f"{len(actual_refs)} reference files validated."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
