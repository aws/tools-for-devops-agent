"""
MkDocs hook: renders the Blogs and Videos pages from docs/blogs/posts.json.

At build time:
- Checks docs/blogs/posts.json and docs/blogs/tags.json. An error stops the
  build, so `mkdocs build --strict` in CI catches a bad entry before it merges.
- Replaces the <!-- blog-posts --> marker on each page in PAGES with that
  page's posts, newest first. The Blogs page lists written and audio posts,
  and the Videos page lists videos.

The posts are static HTML, so the list works without JavaScript and the site
search indexes it. docs/javascripts/blogs.js adds the search and filters.
"""

import datetime
import html
import json
import re
import urllib.parse
from pathlib import Path

try:
    from mkdocs.exceptions import PluginError
except ImportError:  # the unit tests run without mkdocs installed
    class PluginError(Exception):
        pass

MARKER = "<!-- blog-posts -->"
FORMATS = [("written", "Written"), ("video", "Video"), ("audio", "Audio")]
# Page source path -> the formats it lists. Every format must be on one page.
PAGES = {
    "blogs/index.md": ["written", "audio"],
    "videos/index.md": ["video"],
}
REQUIRED = {
    "title": str, "url": str, "authors": list, "date": str, "source": str,
    "official": bool, "format": str, "description": str, "tags": list,
}
# The keys an entry may carry beside the required ones. Any other key is a typo,
# and the hook would ignore it: an entry spelling "duratoin" would publish with
# no duration and a green build.
OPTIONAL = {"duration"}
# A card shows the description in full, so a long one crowds out the next card.
MAX_DESCRIPTION_WORDS = 25
# The filters list a post under every tag it carries, so a card that claims many
# tags shows up in searches the post does not answer.
MAX_TAGS = 5
# A description is one sentence, so a sentence may end only at the end of it.
# The space is what makes it a break: "3.5 million" and "aws.amazon.com" are not
# sentence ends. An abbreviation followed by more words, such as "U.S. agencies",
# reads as one here, which is a reason to rewrite it rather than an exception.
SENTENCE_BREAK_RE = re.compile(r"""[.!?]["')\]]*\s+\S""")
# Hosts that decide an entry's "official" value, which describes the site or
# channel rather than the author. AWS owns the AWS Blogs, and anyone with an AWS
# Builder ID can publish on AWS Builder Center, so neither host leaves a choice.
# A host that is not listed does: a YouTube URL does not say who owns the channel.
OFFICIAL_BY_HOST = {
    "aws.amazon.com": True,
    "builder.aws.com": False,
}
# The host carries no "@", so a URL with credentials in it cannot be published
# verbatim. A path may contain "@", as an author URL on some sites does.
URL_RE = re.compile(r"^https://[^\s\"'<>@/]+(/[^\s\"'<>]*)?$")
# Optional "duration" for a video or audio entry, as shown on the source: M:SS or
# H:MM:SS. Minutes and seconds run to 59, so "7:99" is rejected.
DURATION_RE = re.compile(r"^(?:(\d+):([0-5]\d)|(\d{1,2})):([0-5]\d)$")
# A date must be canonical ISO. date.fromisoformat() also accepts "20261201",
# which sorts above every real date and defeats the date filter.
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_posts: list = []


def on_pre_build(config, **kwargs):
    global _posts
    blogs_dir = Path(config["docs_dir"]) / "blogs"
    tags = _load_tags(blogs_dir / "tags.json")
    _posts = _load_posts(blogs_dir / "posts.json", tags)


def on_page_markdown(markdown, page, config, files, **kwargs):
    formats = PAGES.get(page.file.src_uri)
    if formats is None:
        return markdown
    if MARKER not in markdown:
        raise PluginError(f"{page.file.src_uri} must contain {MARKER}")
    return markdown.replace(MARKER, _render(_posts, formats))


def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise PluginError(f"{path}: {e}") from e


def _load_tags(path: Path) -> set:
    data = _load_json(path)
    names, aliases = set(), set()
    for t in data.get("tags", []):
        name = t.get("name")
        if not isinstance(name, str) or not name:
            raise PluginError(f"{path}: every tag needs a name")
        if name in names:
            raise PluginError(f"{path}: tag '{name}' is listed twice")
        names.add(name)
        for a in t.get("aliases", []):
            if a in aliases:
                raise PluginError(f"{path}: alias '{a}' belongs to two tags")
            aliases.add(a)
    return names


def _load_posts(path: Path, tags: set) -> list:
    data = _load_json(path)
    if not isinstance(data, list):
        raise PluginError(f"{path}: must be a JSON array of posts")
    errors, urls = [], set()
    for i, p in enumerate(data):
        where = f"{path.name} entry {i} ({p.get('url', 'no url') if isinstance(p, dict) else '?'})"
        if not isinstance(p, dict):
            errors.append(f"{where}: must be an object")
            continue
        for key, kind in REQUIRED.items():
            if not isinstance(p.get(key), kind):
                errors.append(f"{where}: '{key}' must be a {kind.__name__}")
        if errors and errors[-1].startswith(where):
            continue
        if not URL_RE.match(p["url"]):
            errors.append(f"{where}: url must be an https:// link")
        if p["url"] in urls:
            errors.append(f"{where}: url is listed twice")
        urls.add(p["url"])
        try:
            if not DATE_RE.match(p["date"]):
                raise ValueError("not canonical YYYY-MM-DD")
            datetime.date.fromisoformat(p["date"])
        except ValueError:
            errors.append(f"{where}: date must be YYYY-MM-DD")
        if "duration" in p and not (
            isinstance(p["duration"], str) and DURATION_RE.match(p["duration"])
        ):
            errors.append(f"{where}: duration must look like 7:58 or 1:00:36")
        if "duration" in p and p.get("format") == "written":
            errors.append(f"{where}: duration belongs on a video or audio entry, not a written one")
        unknown_keys = sorted(k for k in p if k not in REQUIRED and k not in OPTIONAL)
        if unknown_keys:
            errors.append(
                f"{where}: unknown keys, which the hook ignores: {', '.join(unknown_keys)}"
            )
        if p["format"] not in dict(FORMATS):
            errors.append(f"{where}: format must be one of {', '.join(dict(FORMATS))}")
        if not p["authors"] or not all(isinstance(a, str) and a.strip() for a in p["authors"]):
            errors.append(f"{where}: authors must list at least one name")
        if not str(p["source"]).strip():
            errors.append(f"{where}: source must not be empty")
        if len(p["tags"]) != len(set(p["tags"])):
            errors.append(f"{where}: the same tag is listed twice")
        if not p["title"].strip() or not p["description"].strip():
            errors.append(f"{where}: title and description must not be empty")
        if not p["tags"]:
            errors.append(f"{where}: add at least one tag")
        if len(p["tags"]) > MAX_TAGS:
            errors.append(
                f"{where}: {len(p['tags'])} tags, and an entry takes at most {MAX_TAGS}"
            )
        words = len(p["description"].split())
        if words > MAX_DESCRIPTION_WORDS:
            errors.append(
                f"{where}: description is {words} words, and takes at most {MAX_DESCRIPTION_WORDS}"
            )
        if SENTENCE_BREAK_RE.search(p["description"].strip()):
            errors.append(f"{where}: description must be one sentence")
        host = (urllib.parse.urlsplit(p["url"]).hostname or "").removeprefix("www.")
        if host in OFFICIAL_BY_HOST and p["official"] is not OFFICIAL_BY_HOST[host]:
            errors.append(
                f"{where}: official must be {str(OFFICIAL_BY_HOST[host]).lower()} on {host}"
            )
        unknown = [t for t in p["tags"] if t not in tags]
        if unknown:
            errors.append(f"{where}: tags not in tags.json: {', '.join(map(str, unknown))}")
    if errors:
        raise PluginError("Blog posts are not valid:\n  " + "\n  ".join(errors))
    return sorted(data, key=lambda p: (p["date"], p["title"]), reverse=True)


def _render(posts: list, formats: list) -> str:
    """Render one list per format. A heading is added only when the page has more than one."""
    groups = [
        (fmt, heading, [p for p in posts if p["format"] == fmt])
        for fmt, heading in FORMATS if fmt in formats
    ]
    groups = [g for g in groups if g[2]]
    out = []
    for fmt, heading, items in groups:
        if len(groups) > 1:
            out.append(f"## {heading} {{ #{fmt} }}\n")
        out.append(f'<div class="blog-list" data-format="{fmt}">')
        out.extend(_render_post(p) for p in items)
        out.append("</div>\n")
    return "\n".join(out)


def _render_post(p: dict) -> str:
    e = lambda s: html.escape(s, quote=True)  # noqa: E731
    day = datetime.date.fromisoformat(p["date"])
    kind = "aws" if p["official"] else "community"
    badge = (
        '<span class="tag tag-service">AWS</span>' if p["official"]
        else '<span class="tag tag-agent">Community</span>'
    )
    tags = " ".join(
        f'<button type="button" class="tag tag-domain blog-tag" data-tag="{e(t)}">{e(t)}</button>'
        for t in p["tags"]
    )
    # The card reuses the catalog classes in stylesheets/extra.css (skill-card,
    # skill-meta, skill-author, skill-tags, tag-*), so posts look like catalog entries.
    return (
        f'<article class="skill-card blog-post" data-date="{e(p["date"])}" data-kind="{kind}" '
        f'data-source="{e(p["source"])}" data-tags="{e("|".join(p["tags"]))}">'
        f'<p class="blog-post-title"><a href="{e(p["url"])}" target="_blank" rel="noopener">{e(p["title"])}</a></p>'
        f'<div class="skill-meta">{badge} <span class="skill-author">'
        f'<time datetime="{e(p["date"])}">{day.day} {day:%b %Y}</time>'
        f' · {e(", ".join(p["authors"]))} · {e(p["source"])}'
        + (f' · {e(p["duration"])}' if p.get("duration") else "")
        + "</span></div>"
        f'<p>{e(p["description"])}</p>'
        f'<div class="skill-tags">{tags}</div>'
        "</article>"
    )
