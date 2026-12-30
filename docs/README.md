# How the documentation site works

The site at [aws.github.io/tools-for-devops-agent](https://aws.github.io/tools-for-devops-agent/) is built with [MkDocs](https://www.mkdocs.org/) and the [Material for MkDocs](https://squidfunk.github.io/mkdocs-material/) theme. GitHub Actions builds it from `main` and publishes it to GitHub Pages. There is no `gh-pages` branch.

This file is not published. `exclude_docs` in `mkdocs.yml` keeps it out of the site. Without that setting, the strict build fails because `README.md` and `index.md` both claim the home page.

## Build and deploy

| Workflow | When it runs | What it does |
|---|---|---|
| [`build-docs.yml`](../.github/workflows/build-docs.yml) | Every pull request, and every push to `main` | Runs `mkdocs build --strict`. It deploys nothing. |
| [`deploy-docs.yml`](../.github/workflows/deploy-docs.yml) | A push to `main` that changes the site sources (see below), or a manual run | Builds the site, uploads the `site/` folder as a Pages artifact and deploys it. |

`deploy-docs.yml` runs only when a push changes one of these paths:

- `docs/**`
- `mkdocs.yml`
- `skills/*/SKILL.md` and `skills/*/README.md`
- `mcp/*/README.md`
- `custom-agents/*/README.md`
- `.github/workflows/deploy-docs.yml`

A change to any other file does not update the site until the next push that matches. To publish without such a change, run the workflow from the Actions tab (`workflow_dispatch`).

Both workflows install `mkdocs-material==9.6.14`. The dependencies of that package are not pinned.

## What is in `docs/`

| Path | Purpose |
|---|---|
| `index.md` | Home page. It uses HTML blocks styled by `stylesheets/extra.css`. |
| `getting-started.md` | Hand-written page. |
| `blogs/`, `videos/` | The Blogs and Videos pages and their shared data. See [Blogs and Videos pages](#blogs-and-videos-pages). |
| `skills/index.md`, `custom-agents/index.md`, `mcp-servers/index.md` | Catalog pages. Each holds an empty `<div>` that `javascripts/catalog.js` fills with cards. |
| `hooks/*.py` | MkDocs hooks that generate the catalog data and pages at build time. |
| `javascripts/catalog.js` | Reads the generated JSON and renders the catalog cards and group-by buttons. Output is sanitised with DOMPurify, which loads from jsDelivr. |
| `stylesheets/extra.css` | Theme overrides, the home page hero and the catalog card styles. |
| `assets/` | Logo and favicon. |

## Generated content

Most of the site is generated from the tool folders, so a new skill, custom agent or MCP server appears on the site with no change to `docs/`.

`mkdocs.yml` registers three hooks. Each runs in `on_pre_build`:

| Hook | Reads | Writes |
|---|---|---|
| `hooks/skills_catalog.py` | `skills/*/SKILL.md` front matter and `skills/*/README.md` | `javascripts/skills-data.json` and one page per skill at `skills/<name>.md` |
| `hooks/agents_catalog.py` | `custom-agents/*/README.md` | `javascripts/agents-data.json` and `custom-agents/<name>.md` |
| `hooks/mcp_catalog.py` | `mcp/*/README.md` | `javascripts/mcp-data.json` and `mcp-servers/<name>.md` |

Each hook also adds its generated pages under the matching `Catalog` entry in `nav`. It changes the navigation in memory only, so `mkdocs.yml` stays the same.

A generated page is the tool's `README.md` with a "View on GitHub" button and an author and tags block added after the first heading. If there is no `README.md`, the page is built from the skill description.

The generated files are listed in `.gitignore`. Do not commit them. Do not edit them either: the next build overwrites them.

The hooks write a file only when its content changes, so `mkdocs serve` does not rebuild in a loop.

For the rules that control how a tool shows on the site (display names, acronyms, skill tags on agent cards, link formats), see "Common Review Findings" in [CONTRIBUTING.md](../CONTRIBUTING.md) and [`.kiro/steering/project-conventions.md`](../.kiro/steering/project-conventions.md).

### Leaving out `aws-support-managed` skills

While `extra.skills_catalog.show_aws_support_managed` in `mkdocs.yml` is `false`, `hooks/skills_catalog.py` leaves out every skill whose `metadata.tier` is `aws-support-managed`, and any skill whose front matter can't be read, since its tier is unknown. They get no catalog card, page or navigation entry, so the site search doesn't find them either. The build log names each one and says why. A page that an earlier local build wrote for one is removed. The skills stay in the repository.

The setting keeps that tier off the site until it launches. To list the skills, set it to `true`. The build fails if it is missing or isn't `true` or `false`.

While it's `false`, the strict build fails if another page names one of these skills, such as a custom agent that needs one or a connector that lists one, and the log names the page. The check reads each page's Markdown and front matter, links included. A page names `my-skill` with its folder name in any case (`my-skill`, `_my-skill_`, `My-Skill`), or with its display name with each word capitalized (`My Skill`, `MY SKILL`), even across a line break. Lowercase words such as "my skill" don't count, since they're usually just words. A name counts only as a whole word, so `my-skill-report` and `my-skills` don't name `my-skill`, and nor does `My Skill Report` when `my-skill-report` is another skill, custom agent, connector or MCP server.

## Blogs and Videos pages

The Blogs page lists written posts (and audio, when there is any) about AWS Ops Agent (formerly AWS DevOps Agent), and the Videos page lists videos. Both pages read the same data, not Markdown:

| File | Purpose |
|---|---|
| `blogs/posts.json` | One entry per post. |
| `blogs/tags.json` | The tags a post can use, the source-site spellings each tag replaces (`aliases`), and source-site tags that are not used (`ignored_platform_tags`). |
| `blogs/index.md`, `videos/index.md` | Each page's introduction and notice. The hook puts the page's posts where `<!-- blog-posts -->` is. `PAGES` in the hook sets which formats each page lists. |
| `hooks/blogs_catalog.py` | Checks both JSON files and renders the posts as static HTML, one section per format. |
| `javascripts/blogs.js` | Adds the search box and the tag, source, publisher and date filters. Both pages show the last 3 months at first; `data-default-since` on the page's `blog-filters` element changes that. A filter that differs from its default is kept in the URL query, so a filtered view can be shared. |

To add a post, add an entry to `blogs/posts.json`:

```json
{
  "title": "Title as shown on the post",
  "url": "https://example.com/post",
  "authors": ["Author Name"],
  "date": "2026-01-31",
  "source": "AWS Builder Center",
  "official": false,
  "format": "written",
  "description": "One sentence, 25 words or fewer, on what the post shows.",
  "tags": ["Investigations", "Amazon EKS"],
  "duration": "7:58"
}
```

- `official` is `true` only for posts on the [AWS Blogs](https://aws.amazon.com/blogs/) and videos on a channel that AWS owns. It describes the site or channel, not the author. Anyone with an AWS Builder ID can publish on [AWS Builder Center](https://builder.aws.com/), so a Builder Center post is `false`, even when an AWS employee wrote it.
- `format` is `written`, `video` or `audio`. A `video` entry appears on the Videos page.
- `duration` is optional, and belongs on a video or audio entry. Write it as the source shows it, `M:SS` or `H:MM:SS`, and the card shows it after the source. Minutes and seconds run to 59, so `7:99` is rejected. Leave it out for a written post.
- Use the date shown on the post, not a search engine's date.
- Use one to five tags from `blogs/tags.json`. To pick them, find the post's tags on its own site in the `aliases` lists. Add a new tag only when no tag fits, and add the source-site spelling to its `aliases`.
- Copy the title exactly as the post shows it.

The build fails if an entry has a missing field, a tag that is not in `blogs/tags.json`, a URL that does not start with `https://`, a duplicate URL or a bad date. It also fails on a date that is not canonical `YYYY-MM-DD`, such as `20260131`, which would otherwise sort above every real date; a URL carrying credentials, such as `https://user:secret@example.com/`; an empty `source`; an author name that is only whitespace; the same tag listed twice; and a `duration` that is not `M:SS` or `H:MM:SS`.

It fails on the limits above as well: a `description` of more than 25 words or of more than one sentence; more than five tags; a `duration` on a `written` entry; and an `official` value the host contradicts, which is `aws.amazon.com` with `false` or `builder.aws.com` with `true`. A host the hook does not list leaves `official` to the author, since a YouTube URL does not say who owns the channel. The build also fails on a key that is none of those listed above, because the hook ignores a key it does not know: an entry spelling `duratoin` would otherwise publish with no duration and a green build.

A sentence ends where a `.`, `!` or `?` is followed by a space and another word, so a decimal such as `3.5` and a host name such as `health.aws.amazon.com` end none. An abbreviation followed by more words, such as "U.S. agencies", reads as a second sentence; rewrite the description rather than treating it as an exception.

`tests/test_blogs_catalog.py` tests each of these checks, and also fails if a tag in `blogs/tags.json` is not used by any post, if a page named in the hook's `PAGES` does not exist or lacks the marker, or if a page starts on a date window the filter script does not offer.

## Add a hand-written page

1. Add the Markdown file under `docs/`, for example `docs/my-page.md`.
2. Add it to `nav` in `mkdocs.yml`. With `navigation.tabs` on, a top-level `nav` entry shows as a tab.
3. Link to other pages in `docs/` with relative paths. Link to files outside `docs/` with a full `https://github.com/aws/tools-for-devops-agent/blob/main/...` URL. A relative link to a file outside `docs/` fails the strict build.
4. Build the site locally (see below).

## Build the site locally

```bash
python3 -m venv venv && . venv/bin/activate
python3 -m pip install mkdocs-material==9.6.14
mkdocs build --strict   # same check as CI; output goes to site/
mkdocs serve            # preview at http://127.0.0.1:8000/tools-for-devops-agent/
```

`mkdocs serve` rebuilds when a file under `docs/` changes, but it does not reload a changed hook. After you edit a file in `hooks/`, stop the server and start it again.

`--strict` makes every warning an error. A common cause is a relative link to a file that does not exist or is outside `docs/`.
