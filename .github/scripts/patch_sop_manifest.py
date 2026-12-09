#!/usr/bin/env python3
"""Build or check the SOP command manifest of the patch-failure-remediation skill.

The skill sends SOP code blocks to instances with ``AWS-RunShellScript`` and
``AWS-RunPowerShellScript``. Those documents run any script they are given, so the
manifest records a SHA-256 for every instance code block in the SOPs. The skill puts
the hash in each command's ``Comment``, and the operator's audit command hashes every
script that was actually sent and looks it up here: a command that is not an SOP
block, or that claims a different block than it ran, is reported.

Usage::

    python3 .github/scripts/patch_sop_manifest.py          # rewrite the manifest
    python3 .github/scripts/patch_sop_manifest.py --check  # exit 1 if it is stale

``tests/test_patch_sop_manifest.py`` runs the check in CI, so a change to an SOP
fails until the manifest is regenerated.

Hashed text: the lines between a block's opening and closing fences, joined with
``\\n``, with no trailing newline (CR characters are dropped). ``aws-cli`` blocks
are operator commands that never reach an instance, so they are not listed.

Keys, one per block and platform (``linux`` for bash, ``windows`` for powershell):

- ``step <N>``         a block under ``### Step <N>`` in Remediation Steps
- ``restore <N>``      a block under ``### Restore Step <N>`` in Restore After Patching
- ``diagnosis <K>``    the K-th block for that platform in Diagnosis
- ``validation <K>``   the K-th block for that platform in Validation
- ``rollback <K>``     the K-th block for that platform in Rollback
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "patch-failure-remediation"
SOP_DIR = SKILL_DIR / "references" / "sops"
MANIFEST_PATH = SKILL_DIR / "references" / "sop-manifest.json"

PLATFORMS = {"bash": "linux", "powershell": "windows"}
OPERATOR_LANGS = {"aws-cli"}
FENCE = re.compile(r"^```(\S*)\s*$")
SOP_FILE = re.compile(r"^sop-(\d{3})-.+\.md$")
STEP_HEADING = re.compile(r"^Step (\d+)\b")
RESTORE_HEADING = re.compile(r"^Restore Step (\d+)\b")
COUNTED_SECTIONS = {"Diagnosis": "diagnosis", "Validation": "validation", "Rollback": "rollback"}


class ManifestError(Exception):
    """An SOP has an instance code block the manifest can't key."""


def block_hash(text: str) -> str:
    """SHA-256 of a code block's text in the canonical form described above."""
    canonical = text.replace("\r", "").rstrip("\n")
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sop_blocks(path: Path) -> dict[str, dict[str, str]]:
    """Return {key: {platform: sha256}} for one SOP file."""
    sop_id = "SOP-" + SOP_FILE.match(path.name).group(1)
    blocks: dict[str, dict[str, str]] = {}
    counts: dict[tuple[str, str], int] = {}
    section = heading = lang = None
    body: list[str] | None = None
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if body is not None:
            if FENCE.match(line) and FENCE.match(line).group(1) == "":
                if lang in PLATFORMS:
                    key = block_key(sop_id, number, section, heading, lang, counts)
                    if key is not None:
                        platform = PLATFORMS[lang]
                        if platform in blocks.setdefault(key, {}):
                            raise ManifestError(f"{path.name}:{number}: second {lang} block for {key}")
                        blocks[key][platform] = block_hash("\n".join(body))
                body = None
                continue
            body.append(line)
            continue
        fence = FENCE.match(line)
        if fence:
            lang = fence.group(1)
            if lang not in PLATFORMS and lang not in OPERATOR_LANGS:
                raise ManifestError(f"{path.name}:{number}: code block language {lang!r} is not bash, powershell or aws-cli")
            body = []
        elif line.startswith("## "):
            section, heading = line[3:].strip(), None
        elif line.startswith("### "):
            heading = line[4:].strip()
    if body is not None:
        raise ManifestError(f"{path.name}: unclosed code block")
    return blocks


def block_key(sop_id, number, section, heading, lang, counts):
    if section == "Remediation Steps":
        match = STEP_HEADING.match(heading or "")
        if not match:
            raise ManifestError(f"{sop_id} line {number}: instance block in Remediation Steps is not under '### Step <N>'")
        return f"step {int(match.group(1))}"
    if section == "Restore After Patching":
        match = RESTORE_HEADING.match(heading or "")
        if not match:
            raise ManifestError(f"{sop_id} line {number}: instance block in Restore After Patching is not under '### Restore Step <N>'")
        return f"restore {int(match.group(1))}"
    if section in COUNTED_SECTIONS:
        name = COUNTED_SECTIONS[section]
        counts[(name, lang)] = counts.get((name, lang), 0) + 1
        return f"{name} {counts[(name, lang)]}"
    return None  # other sections (Prevention, notes) are never sent to an instance


def build() -> dict:
    sops = {}
    for path in sorted(SOP_DIR.glob("sop-*.md")):
        if SOP_FILE.match(path.name):
            sops["SOP-" + SOP_FILE.match(path.name).group(1)] = sop_blocks(path)
    return {
        "description": (
            "SHA-256 of every SOP code block the skill may send to an instance. Generated by "
            ".github/scripts/patch_sop_manifest.py; do not edit by hand."
        ),
        "algorithm": "sha256",
        "hashed_text": "the lines between the code block's fences, joined with \\n, no trailing newline",
        "comment_format": "<SOP-ID> <key> sha256:<first 16 hex characters>",
        "sops": sops,
    }


def render(manifest: dict) -> str:
    return json.dumps(manifest, indent=1, sort_keys=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 if the manifest is out of date")
    args = parser.parse_args(argv)
    try:
        expected = render(build())
    except ManifestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.check:
        current = MANIFEST_PATH.read_text(encoding="utf-8") if MANIFEST_PATH.exists() else ""
        if current != expected:
            print(f"{MANIFEST_PATH.relative_to(ROOT)} is out of date; run python3 .github/scripts/patch_sop_manifest.py", file=sys.stderr)
            return 1
        print(f"{MANIFEST_PATH.relative_to(ROOT)} is up to date")
        return 0
    MANIFEST_PATH.write_text(expected, encoding="utf-8")
    print(f"wrote {MANIFEST_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
