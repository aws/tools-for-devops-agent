"""Tests for .github/scripts/patch_sop_manifest.py and the generated SOP manifest."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".github" / "scripts"))

import patch_sop_manifest as psm  # noqa: E402


def write_sop(directory: Path, body: str) -> Path:
    path = directory / "sop-999-test.md"
    path.write_text(body, encoding="utf-8")
    return path


class ManifestIsCurrent(unittest.TestCase):
    def test_manifest_matches_the_sops(self):
        self.assertEqual(psm.main(["--check"]), 0, "run python3 .github/scripts/patch_sop_manifest.py")

    def test_every_sop_is_listed(self):
        manifest = json.loads(psm.MANIFEST_PATH.read_text(encoding="utf-8"))
        files = sorted(p.name[:7].upper() for p in psm.SOP_DIR.glob("sop-*.md"))
        self.assertEqual(sorted(manifest["sops"]), files)


class SkillSize(unittest.TestCase):
    # A larger SKILL.md failed to load in the Agent Space before; detail belongs in references/.
    LIMIT = 24_000

    def test_skill_md_stays_under_the_limit(self):
        size = len((psm.SKILL_DIR / "SKILL.md").read_text(encoding="utf-8"))
        self.assertLessEqual(size, self.LIMIT, f"SKILL.md is {size} characters; move detail into references/")


class BlockHash(unittest.TestCase):
    def test_canonical_form(self):
        self.assertEqual(psm.block_hash("a\nb"), psm.block_hash("a\r\nb\n\n"))
        self.assertNotEqual(psm.block_hash("a\nb"), psm.block_hash("a\nb "))


class SopBlocks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_keys_and_platforms(self):
        path = write_sop(self.dir, "\n".join([
            "## Diagnosis", "```bash", "d1", "```", "```bash", "d2", "```", "```powershell", "w1", "```",
            "## Remediation Steps", "### Step 1: Do", "```bash", "s1", "```", "```aws-cli", "aws x", "```",
            "## Restore After Patching", "### Restore Step 1: Undo", "```bash", "r1", "```",
            "## Validation", "```bash", "v1", "```",
            "## Prevention", "```bash", "p1", "```",
        ]))
        blocks = psm.sop_blocks(path)
        self.assertEqual(blocks["diagnosis 1"]["linux"], psm.block_hash("d1"))
        self.assertEqual(blocks["diagnosis 2"]["linux"], psm.block_hash("d2"))
        self.assertEqual(blocks["diagnosis 1"]["windows"], psm.block_hash("w1"))
        self.assertEqual(blocks["step 1"], {"linux": psm.block_hash("s1")})
        self.assertEqual(blocks["restore 1"], {"linux": psm.block_hash("r1")})
        self.assertIn("validation 1", blocks)
        self.assertEqual(len(blocks), 5)  # aws-cli and Prevention blocks are not listed

    def test_step_block_without_step_heading_fails(self):
        path = write_sop(self.dir, "## Remediation Steps\n### Notes\n```bash\nx\n```\n")
        with self.assertRaises(psm.ManifestError):
            psm.sop_blocks(path)

    def test_unknown_language_fails(self):
        path = write_sop(self.dir, "## Diagnosis\n```sh\nx\n```\n")
        with self.assertRaises(psm.ManifestError):
            psm.sop_blocks(path)

    def test_two_blocks_for_one_step_fail(self):
        path = write_sop(self.dir, "## Remediation Steps\n### Step 1\n```bash\na\n```\n```bash\nb\n```\n")
        with self.assertRaises(psm.ManifestError):
            psm.sop_blocks(path)


if __name__ == "__main__":
    unittest.main()
