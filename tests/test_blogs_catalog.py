"""Unit tests for docs/hooks/blogs_catalog.py, the hook that renders the Blogs page.

The hook checks docs/blogs/posts.json against docs/blogs/tags.json and stops the
site build on a bad entry. These tests check the real data files and the checks
themselves, and that text from a post is escaped in the page. Run with:

    python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import copy
import datetime
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLOGS = ROOT / "docs" / "blogs"
HOOK = ROOT / "docs" / "hooks" / "blogs_catalog.py"

GOOD = {
    "title": "A post",
    "url": "https://example.com/post",
    "authors": ["An Author"],
    "date": "2026-01-02",
    "source": "Example",
    "official": False,
    "format": "written",
    "description": "What the post shows.",
    "tags": ["Investigations"],
}


def _load_hook():
    """Import the hook by path, since docs/hooks isn't a package."""
    spec = importlib.util.spec_from_file_location("blogs_catalog", HOOK)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


hook = _load_hook()


class DataFileTests(unittest.TestCase):
    """The committed posts.json and tags.json pass the hook's checks."""

    def test_posts_are_valid(self):
        tags = hook._load_tags(BLOGS / "tags.json")
        posts = hook._load_posts(BLOGS / "posts.json", tags)
        self.assertGreater(len(posts), 0)

    def test_every_tag_is_used(self):
        tags = hook._load_tags(BLOGS / "tags.json")
        posts = json.loads((BLOGS / "posts.json").read_text(encoding="utf-8"))
        used = {t for p in posts for t in p["tags"]}
        self.assertEqual(sorted(tags - used), [], "remove unused tags from tags.json")


class CheckTests(unittest.TestCase):
    """Each check rejects the entry it is meant to reject."""

    tags = {"Investigations"}

    def _load(self, posts):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "posts.json"
            path.write_text(json.dumps(posts), encoding="utf-8")
            return hook._load_posts(path, self.tags)

    def _rejects(self, **changes):
        post = copy.deepcopy(GOOD)
        post.update(changes)
        with self.assertRaises(hook.PluginError):
            self._load([post])

    def test_accepts_a_good_post(self):
        self.assertEqual(len(self._load([GOOD])), 1)

    def test_rejects_an_unknown_tag(self):
        self._rejects(tags=["investigations"])

    def test_rejects_no_tags(self):
        self._rejects(tags=[])

    def test_rejects_a_non_https_url(self):
        self._rejects(url="http://example.com/post")
        self._rejects(url="javascript:alert(1)")

    def test_rejects_a_bad_date(self):
        self._rejects(date="2026-13-01")

    def test_rejects_an_unknown_format(self):
        self._rejects(format="podcast")

    def test_rejects_a_missing_field(self):
        post = copy.deepcopy(GOOD)
        del post["description"]
        with self.assertRaises(hook.PluginError):
            self._load([post])

    def test_rejects_a_duplicate_url(self):
        with self.assertRaises(hook.PluginError):
            self._load([GOOD, GOOD])

    def test_rejects_a_bad_duration(self):
        self._rejects(duration="8 minutes")
        self._rejects(duration="99:99:99:99")
        self._rejects(duration=758)

    def test_accepts_a_duration(self):
        self.assertEqual(len(self._load([dict(GOOD, duration="1:00:36")])), 1)

    def test_rejects_a_url_with_credentials(self):
        self._rejects(url="https://user:secret@example.com/post")

    def test_rejects_a_non_canonical_date(self):
        # date.fromisoformat() accepts this, and it would sort above every real date.
        self._rejects(date="20260102")
        self._rejects(date="2026-1-2")

    def test_rejects_an_empty_author_name(self):
        self._rejects(authors=["  "])
        self._rejects(authors=[])

    def test_rejects_an_empty_title_or_description(self):
        self._rejects(title="   ")
        self._rejects(description="")

    def test_rejects_a_file_that_is_not_an_array(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "posts.json"
            path.write_text(json.dumps({"posts": []}), encoding="utf-8")
            with self.assertRaises(hook.PluginError):
                hook._load_posts(path, self.tags)

    def test_rejects_an_entry_that_is_not_an_object(self):
        with self.assertRaises(hook.PluginError):
            self._load(["just a string"])

    def test_rejects_a_malformed_tags_value(self):
        # A string is iterable, so an unguarded check would read it character by character.
        self._rejects(tags="Investigations")

    def test_sorts_newest_first(self):
        older = dict(GOOD, url="https://example.com/older", date="2025-12-01")
        self.assertEqual([p["date"] for p in self._load([older, GOOD])], ["2026-01-02", "2025-12-01"])


class RenderTests(unittest.TestCase):
    def test_escapes_post_text(self):
        post = dict(GOOD, title='<script>alert("x")</script>', authors=['A "quoted" name'])
        out = hook._render([post], ["written"])
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)
        self.assertIn("A &quot;quoted&quot; name", out)

    def test_lists_only_the_page_formats(self):
        video = dict(GOOD, url="https://example.com/video", format="video", title="A video")
        out = hook._render([GOOD, video], ["video"])
        self.assertIn("A video", out)
        self.assertNotIn("A post", out)

    def test_headings_only_when_a_page_has_two_formats(self):
        audio = dict(GOOD, url="https://example.com/audio", format="audio")
        self.assertNotIn("## Written", hook._render([GOOD], ["written", "audio"]))
        both = hook._render([GOOD, audio], ["written", "audio"])
        self.assertIn("## Written", both)
        self.assertIn("## Audio", both)

    def test_every_format_is_on_a_page(self):
        on_pages = {f for formats in hook.PAGES.values() for f in formats}
        self.assertEqual(sorted(on_pages), sorted(dict(hook.FORMATS)))

    def test_every_page_in_pages_exists_and_carries_the_marker(self):
        """A typo in a PAGES key would publish an empty page with a green strict build."""
        for src in hook.PAGES:
            page = ROOT / "docs" / src
            self.assertTrue(page.is_file(), f"PAGES names {src}, which does not exist")
            self.assertIn(hook.MARKER, page.read_text(encoding="utf-8"),
                          f"{src} does not contain {hook.MARKER}")


class DefaultWindowTests(unittest.TestCase):
    """A page's starting date filter must not hide most of that page's own entries.

    docs/javascripts/blogs.js computes the window from the reader's clock, so a page
    whose newest entry is older than its window shows a near-empty list, and keeps
    emptying as time passes with no change in this repository. This test fails when
    that happens, which is the warning that the page or its default needs attention.
    """

    def test_each_page_default_window_shows_most_of_its_entries(self):
        tags = hook._load_tags(BLOGS / "tags.json")
        posts = hook._load_posts(BLOGS / "posts.json", tags)
        today = datetime.date.today()
        for src, formats in hook.PAGES.items():
            page = (ROOT / "docs" / src).read_text(encoding="utf-8")
            m = re.search(r'data-default-since="([^"]*)"', page)
            months = m.group(1) if m else "3"
            entries = [p for p in posts if p["format"] in formats]
            if not entries or months == "all":
                continue
            cutoff = (today - datetime.timedelta(days=31 * int(months))).isoformat()
            shown = sum(1 for p in entries if p["date"] >= cutoff)
            self.assertGreaterEqual(
                shown, len(entries) // 3,
                f"{src} starts on the last {months} months, which today shows only "
                f"{shown} of {len(entries)} entries. Widen data-default-since or add "
                f"newer entries.")


class TagFileTests(unittest.TestCase):
    """_load_tags rejects a tags.json that would make two tags mean the same thing."""

    def _load(self, doc):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "tags.json"
            path.write_text(json.dumps(doc), encoding="utf-8")
            return hook._load_tags(path)

    def test_accepts_a_good_file(self):
        self.assertEqual(self._load({"tags": [{"name": "A", "aliases": ["a"]}]}), {"A"})

    def test_rejects_a_tag_with_no_name(self):
        with self.assertRaises(hook.PluginError):
            self._load({"tags": [{"aliases": []}]})

    def test_rejects_a_duplicate_tag_name(self):
        with self.assertRaises(hook.PluginError):
            self._load({"tags": [{"name": "A", "aliases": []}, {"name": "A", "aliases": []}]})

    def test_rejects_an_alias_claimed_by_two_tags(self):
        with self.assertRaises(hook.PluginError):
            self._load({"tags": [{"name": "A", "aliases": ["x"]}, {"name": "B", "aliases": ["x"]}]})


if __name__ == "__main__":
    unittest.main()
