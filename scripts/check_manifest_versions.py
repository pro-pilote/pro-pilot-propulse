#!/usr/bin/env python3
"""Vérifie la cohérence entre skills/manifest.json, les marqueurs helpers et les SKILL.md."""

import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "skills" / "manifest.json"


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    errors = []

    helper = data.get("helpers", {}).get("pro-fulfi.py", {})
    helper_path = ROOT / helper.get("path", "")
    if not helper_path.is_file():
        errors.append(f"Helper introuvable : {helper_path}")
    else:
        first_line = helper_path.read_text(encoding="utf-8").splitlines()[0]
        m = re.match(r"^# PRO_FULFI_HELPER_VERSION=([^\s]+)$", first_line.strip())
        if not m or m.group(1) != helper.get("version"):
            errors.append(
                f"Version pro-fulfi.py:1 ({m.group(1) if m else 'absent'}) != manifest ({helper.get('version')})"
            )
        actual_sha = sha256_file(helper_path)
        if actual_sha != helper.get("sha256"):
            errors.append(f"SHA-256 pro-fulfi.py ({actual_sha}) != manifest ({helper.get('sha256')})")

    skill = data.get("skills", {}).get("pro-fulfi", {})
    skill_path = ROOT / skill.get("path", "")
    if not skill_path.is_file():
        errors.append(f"Skill introuvable : {skill_path}")
    else:
        txt = skill_path.read_text(encoding="utf-8")
        m_fm = re.search(r'^version:\s*["\']?([^"\'\n]+)["\']?\s*$', txt, re.MULTILINE)
        m_cur = re.search(r'^CURRENT_VERSION\s*=\s*["\']([^"\']+)["\']', txt, re.MULTILINE)
        if not m_fm or m_fm.group(1).strip() != skill.get("version"):
            errors.append(
                f"Frontmatter version SKILL.md ({m_fm.group(1).strip() if m_fm else 'absent'}) != manifest ({skill.get('version')})"
            )
        if not m_cur or m_cur.group(1).strip() != skill.get("version"):
            errors.append(
                f"CURRENT_VERSION SKILL.md ({m_cur.group(1).strip() if m_cur else 'absent'}) != manifest ({skill.get('version')})"
            )

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print(
        f"OK: pro-fulfi helper={helper.get('version')} skill={skill.get('version')} sha256={helper.get('sha256')[:12]}..."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
