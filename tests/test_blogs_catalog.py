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
        # On a video entry, so each case fails on the duration's own format rather
        # than on the rule that keeps a duration off a written entry.
        self._rejects(format="video", duration="8 minutes")
        self._rejects(format="video", duration="99:99:99:99")
        self._rejects(format="video", duration=758)
        self._rejects(format="video", duration="7:99")     # seconds run to 59
        self._rejects(format="video", duration="1:60:00")  # so do minutes, when hours are given

    def test_accepts_a_duration(self):
        for duration in ("7:58", "1:00:36"):
            video = dict(GOOD, format="video", duration=duration)
            self.assertEqual(len(self._load([video])), 1)

    def test_rejects_a_url_with_credentials(self):
        self._rejects(url="https://user:secret@example.com/post")

    def test_rejects_a_description_over_the_word_limit(self):
        self._rejects(description="word " * (hook.MAX_DESCRIPTION_WORDS + 1))

    def test_accepts_a_description_at_the_word_limit(self):
        at_limit = dict(GOOD, description="word " * hook.MAX_DESCRIPTION_WORDS)
        self.assertEqual(len(self._load([at_limit])), 1)

    def test_rejects_a_description_of_more_than_one_sentence(self):
        self._rejects(description="What the post shows. And one thing more.")
        self._rejects(description="What does it show? Quite a lot.")

    def test_accepts_a_period_inside_one_sentence(self):
        """A decimal and a domain name end no sentence, so neither may be rejected."""
        for text in ("Cuts the bill by 3.5 percent in one run.",
                     "Reads the status page at health.aws.amazon.com hourly."):
            self.assertEqual(len(self._load([dict(GOOD, description=text)])), 1)

    def test_rejects_a_duration_on_a_written_entry(self):
        self._rejects(duration="7:58")

    def test_rejects_an_unknown_key(self):
        # The hook ignores a key it does not know, so a typo would publish an entry
        # without whatever the author meant it to carry.
        self._rejects(duratoin="7:58")

    def test_rejects_more_than_the_tag_limit(self):
        """The count is what fails here: every tag in the entry is a known one."""
        many = [f"Tag {i}" for i in range(hook.MAX_TAGS + 1)]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "posts.json"
            path.write_text(json.dumps([dict(GOOD, tags=many)]), encoding="utf-8")
            with self.assertRaises(hook.PluginError):
                hook._load_posts(path, set(many))
            path.write_text(json.dumps([dict(GOOD, tags=many[:hook.MAX_TAGS])]), encoding="utf-8")
            self.assertEqual(len(hook._load_posts(path, set(many))), 1)

    def test_rejects_an_official_value_the_host_contradicts(self):
        self._rejects(url="https://aws.amazon.com/blogs/mt/a-post/", official=False)
        self._rejects(url="https://builder.aws.com/content/abc/a-post", official=True)

    def test_accepts_either_official_value_on_an_unlisted_host(self):
        """A YouTube URL does not say who owns the channel, so the author decides."""
        for official in (True, False):
            video = dict(GOOD, url="https://www.youtube.com/watch?v=abc",
                         format="video", official=official)
            self.assertEqual(len(self._load([video])), 1)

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
    """Each page's starting window must be one docs/javascripts/blogs.js offers.

    The script measures the window from the reader's clock, so a page whose entries
    all age past it would open on a near-empty list. The script widens the starting
    window to the narrowest one that still fills the page, so nothing here depends
    on today's date: a test that did would fail every pull request once the entries
    aged, whatever that pull request changed.
    """

    def test_each_page_names_a_window_the_script_offers(self):
        offered = set(re.findall(
            r'\["(\w+)", "(?:Last \d+ months|Any time)"\]',
            (ROOT / "docs" / "javascripts" / "blogs.js").read_text(encoding="utf-8")))
        self.assertTrue(offered, "could not read the Published options from blogs.js")
        for src in hook.PAGES:
            page = (ROOT / "docs" / src).read_text(encoding="utf-8")
            m = re.search(r'data-default-since="([^"]*)"', page)
            if m:
                self.assertIn(m.group(1), offered,
                              f"{src} starts on {m.group(1)!r}, which blogs.js does not offer")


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
