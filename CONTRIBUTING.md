# Contributing Guidelines

Thank you for your interest in contributing to our project. Whether it's a bug report, new feature, correction, or additional
documentation, we greatly value feedback and contributions from our community.

Please read through this document before submitting any issues or pull requests to ensure we have all the necessary
information to effectively respond to your bug report or contribution.

## General Guidelines

Before contributing a new tool or to an existing tool (skill, custom agent, MCP server or any other contribution), make sure you check the following:

1. Check existing tools, issues, and pull requests, to make sure that the tool or functionality you want to contribute doesn't already exist. Note that a new tool might sometimes better fit as an update to an existing tool
2. Create a setup in your AWS account, that can be used to test your tool (meaning, create the relevant AWS resources and simulate relevant scenarios)
3. Check if AWS Ops Agent (formerly AWS DevOps Agent) already has the capability for which you'd like to build the tool (it might be capable of doing what you planned without it). Test it yourself without the tool (more details in the tool-specific guidelines below)
4. If you have concluded that a new tool or update to an existing tool is required, fork the repository, clone the fork, create a [tool request GitHub issue](https://github.com/aws/tools-for-devops-agent/issues/new?template=community-request.yml), and start writing your tool
5. Follow tool-specific guidelines below. Note - in some cases, you may build multiple tools that fit together to serve a specific purpose. For example, a skill for an operations review with a custom agent to run it on schedule, or a skill for investigation of issues in a specific AWS service, with an MCP server that gives it access to additional data sources. In those cases, follow the tool-specific guidelines for each of the tools you intend to contribute
6. Once you're happy with the result, create a PR (see [Contributing via Pull Requests](CONTRIBUTING.md#contributing-via-pull-requests)). A maintainer will review your content

### Keep Your Tool Self-Contained

This repository is for Ops Agent tools: skills, custom agents, and lightweight MCP servers that support them. It isn't a home for broader solutions.

- Your tool can rely on AWS services and APIs, Ops Agent's built-in capabilities and integrations (including the third-party products covered by [connectors](connectors/README.md)), and the skills, custom agents and MCP servers in this repository
- If your skill or custom agent depends on a solution you maintain elsewhere (for example, an application, framework, dashboard or data pipeline), please publish the tool in that solution's repository instead, so you can release and update them together. We can't test, version or support dependencies outside this repository, so pull requests with such dependencies will be closed
- An MCP server is a good fit here when it's lightweight and exists to support an Ops Agent skill or custom agent. General-purpose applications, or ports of them, aren't accepted


### Build the Tool

Here are some common guidelines for building tools for this repo. Before you begin, review the following docs, depending on the tools you plan to build:

1. If you build a skill, review the [Ops Agent skills documentation](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html) and the [Agent Skills specification](https://agentskills.io/home)
2. If you build a custom agent, review the [Ops Agent custom agents documentation](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-custom-agents-index.html) and the [AGENTS.md format docs](https://agents.md/), to understand how to properly write a custom agent
3. If you build an MCP server, review the [MCP documentation](https://modelcontextprotocol.io), and make yourself familiar with the [process of connecting MCP servers to Ops Agent](https://docs.aws.amazon.com/devopsagent/latest/userguide/configuring-integrations-and-knowledge-connecting-mcp-servers.html)

Follow these guidelines for each tool:

1. Create a directory for your skill, custom agent or MCP server, inside the `skills/`, `custom-agents/`, or `mcp/` directory (respectively)
2. If you're building a skill, decide which Ops Agent subagents are relevant to your skill (e.g., Chat tasks, Incident RCA). If you're building a custom agent, decide which tools and skills are relevant to it
3. Start building your skill, custom agent or MCP server, according to the documentation referenced above. If you're working with an AI tool like Kiro or Claude Code, it would be a good idea to include those links in your prompt
4. Document your tool in a `README.md` file inside your tool's directory
5. Create a `CHANGELOG.md` file for your tool, inside your tool's directory
6. Include a non-production disclaimer in your tool's `README.md` file. Add a note stating that it's a sample code, not intended for production use without additional review and testing, and that users should validate in a non-production environment first

### Images and Videos in a README

The docs site publishes every skill, custom agent and MCP server README, so media in a README has to work both on GitHub and on the site.

- **Don't commit videos.** `.mp4` isn't an allowed skill file type, a published file can be at most 1 MiB, and a committed video stays in git history. Drag the video into a comment box on github.com instead; GitHub hosts it and returns a `https://github.com/user-attachments/assets/...` URL. Use H.264.
- **Link a video with a Markdown link**, for example `[Watch the demo (2 min)](https://github.com/user-attachments/assets/...)`. A bare URL shows as plain text on the docs site, and GitHub removes a `<video>` tag. Use Markdown rather than HTML for images too: skill previews don't render raw HTML, and the skill check warns on `<img>`.
- **Give every image an absolute URL**, including a thumbnail. Upload it the same way as a video. A skill's docs page is generated in a different folder from its README, so a relative image path breaks `mkdocs build --strict`.
- **In a skill README, put demo videos in a `### Demo videos` subsection at the top of "How to Use This Skill"**, not under the title. The skill's catalog card takes its text from the first line after the title.
- **Check recordings before you upload them.** Uploads are public, so remove account IDs, internal tool names and console URLs.
- **Changing a skill README needs a higher `metadata.version`** and a CHANGELOG entry, because the README is a published file (see [Skill Publishing Rules](#skill-publishing-rules)).

## Tool-Specific Guidelines

### Skills

#### Skill Metadata

Make sure the frontmatter in the `SKILL.md` file includes a `metadata` block with `version`, `author` (your GitHub user, or your team as `org/team`) and `aws-devops-agent-skills.*` fields (see examples in existing skills)

#### Skill Publishing Rules

Skills on `main` are published automatically, so a pull request check ([`.github/workflows/validate-skills.yml`](.github/workflows/validate-skills.yml)) applies these rules to **every** skill in `skills/`, not only to the ones your pull request changes. Errors fail the check. Warnings don't, and they're shown only for skills your pull request touches.

`SKILL.md` frontmatter:

| Field | Rule |
|---|---|
| `name` | Required. Lowercase letters, digits and single hyphens, at most 64 characters, and equal to the folder name. The folder path `skills/<name>` is the skill's permanent identity. `index` is reserved. |
| `description` | Required. 1 to 1,024 characters, counted as Unicode code points. |
| `title` | Optional display name. Non-empty, one line, at most 100 characters. |
| `license`, `compatibility`, `allowed-tools` | Optional. When present, non-empty text; `compatibility` is at most 500 characters. |
| `metadata` | Required. A mapping whose values are all text. Quote any value YAML would otherwise read as a number or true/false, such as `deprecated: "true"`. A key that isn't listed below is a warning, with the nearest known key when there is one. |
| `metadata.author` | Required. One or more GitHub usernames or teams (`org/team`, such as `octo-org/octo-team`) separated by commas, without a leading `@`. |
| `metadata.version` | Required. `MAJOR.MINOR.PATCH`, such as `"1.2.0"`, with no prefix, suffix or leading zeros, at most 32 characters and at most 10 digits in each part. |
| `metadata.summary` | One line, at most 200 characters, shown as the skill's card text in catalogs. A missing or empty summary is a warning for now; it becomes required once every skill has one. |
| `metadata.deprecated` | Optional. `"true"` or `"false"`. |
| `metadata.tier` | Optional. `"aws-managed"`, `"aws-support-managed"` or `"partner-managed"`: who maintains the skill. Use `aws-support-managed` only for a skill whose named owner or team has accepted ongoing AWS Support maintenance. The check can't verify that, so before merge a maintainer confirms it through AWS Support's internal ownership process, then adds the `aws-support-managed-verified` label or a comment saying it was verified. Who opened the pull request isn't the test. Until that tier launches, the docs site leaves these skills out, and the strict build fails if another page names one; see [docs/README.md](docs/README.md#leaving-out-aws-support-managed-skills). Skills only: connector tiers are separate. |
| `metadata.aws-devops-agent-skills.agent-types` | The agents that load the skill, as comma-separated values from [`agent-types.json`](.github/scripts/skill-rules/agent-types.json), such as `"INCIDENT_RCA"`. An unknown value is an error, because this key decides which agents load the skill rather than only how catalogs filter it. `GENERIC` loads the skill for every agent, so it is an error to combine it with another value. A value in that file's `deprecated` list, currently `RELEASE_TESTING`, is an error as a skill's only agent type, because Ops Agent then refuses to create or update the skill; beside another agent type it is accepted with a warning, because Ops Agent no longer runs it, so the value has no effect. Without the key the skill installs as `GENERIC` and loads for every agent, which is a warning. |
| `metadata.aws-devops-agent-skills.*` | Only `agent-types`, `aws-services` and `technical-domains`, each a comma-separated list. Any other key under this prefix, or a misspelling of the prefix, is an error, so a typo can't drop the skill from a filter. For `aws-services` and `technical-domains`, a value not in [`vocabulary.json`](.github/scripts/skill-rules/vocabulary.json) is a warning, with the approved spelling when there is one. |

The frontmatter must be plain YAML that every parser reads the same way. These are rejected: tabs; a byte order mark anywhere; line breaks other than newlines (U+0085, U+2028, U+2029, or a carriage return without a line feed); `---` anywhere but the closing line; anchors (`&`), aliases (`*`), tags (`!`), directives (`%`) and document markers; flow collections (`[...]` or `{...}`); keys that aren't plain text, `<<` keys, and duplicate keys, at any depth; nesting more than 64 levels deep; unquoted values that some parsers read as another type, such as `1e3`, `yes`, `y` or `2026-11-08`; in a double-quoted value, an escaped UTF-16 surrogate such as `\uD83D`, or an escaped line break before a blank line; a block scalar indentation indicator, such as `|2`; a block scalar whose `|` or `>` isn't indented past its key or list item; a block scalar whose first line is indented less than a blank line before it; a `#` right after a closing quote or bracket; a quoted value whose next line isn't indented past its key or list item with spaces; and a block scalar as the last key, unless it is `|-` or `>-`. A top-level key other than the Agent Skills specification's fields and `title` is a warning.

A `SKILL.md` body over 500 lines is a warning, as it is in the skill evaluation tool: move reference material into `references/` and link to it.

Published files. Everything in the skill folder is published and installed into customers' Agent Spaces except `evals/`, `.skilleval.yaml` and `CHANGELOG.md` at the skill root ([`published-files.json`](.github/scripts/skill-rules/published-files.json)). `README.md` and `images/` are published too. For the published files:

- At most 100 files, each at most 1 MiB, and their zip at most 4,128,768 bytes (4 MiB less a margin, because zip sizes vary by tool). The check warns past 90% of each of these limits. The `SKILL.md` frontmatter is at most 32 KiB.
- Each file's extension must be one that `skills/.gitignore` allows. The check reads that list from the base branch, so a new extension takes effect only after the `skills/.gitignore` change that adds it has merged.
- Paths use only letters, digits, `.`, `_` and `-`, are at most 512 characters, have no hidden parts (such as `.DS_Store` or `.gitignore`), no part named `__proto__`, no Windows-reserved names (such as `CON` or `COM1`) and no part ending in a period. No two files or folders differ only in case, and no file has the same path as a folder, ignoring case.
- No file starts with `#!`.

Anywhere in the skill folder, `evals/` included:

- Only regular files: no executable bits, symbolic links or submodules. Remove an executable bit with `git update-index --chmod=-x <path>`.
- No `scripts/` folders.
- No AWS access key IDs or private keys (PEM, OpenSSH, PGP or PuTTY).
- No `cli_debug/` or `sdk_debug/` folders, and no `evals/functional/*/_metadata.json`. The skill evaluation tool writes these unredacted; the run metadata names the AWS account the run used. `skills/.gitignore` already skips them.
- A warning when a pull request adds a line that names an internal host or tool ([`internal-names.json`](.github/scripts/skill-rules/internal-names.json)), since this repository is public.

In published text files, invisible characters are errors, because they can hide instructions from a reviewer while the model still reads them: zero-width and other invisible characters (such as U+200B, U+00AD, U+3164 or U+180B), bidirectional controls, a byte order mark, Unicode tag characters, and variation selectors, except a single U+FE0E or U+FE0F after a character, as emoji use. In published Markdown, active HTML elements (`script`, `iframe`, `embed`, `form`, `style`, `link`, `meta`, `object` and `img`) and links to `javascript:` or `http://` targets are warnings, and so is a `<script>` element in a published `.html` or `.svg` file.

Outside `skills/`: skills are published from GitHub's archive of the whole repository, which must hold exactly what Git holds. So no symbolic link may sit anywhere in the repository, and no root `.gitattributes` line may change how Git archives files under `skills/`: `export-ignore`, `export-subst`, `ident`, `filter`, `working-tree-encoding`, or an `eol`, `text` or `crlf` setting other than `text`, `text=auto`, `eol=lf`, `crlf` or `crlf=input`, which only normalize line endings when files are committed. A macro (`[attr]name ...`) that sets one of these is an error wherever it's defined. Scope such a line to another folder, such as `mcp/**`.

Identity and versions, compared with the base branch:

- A skill folder is never removed or renamed, because installed copies point at its path. To retire a skill, set `metadata.deprecated: "true"` and bump its version. To rename one, deprecate the old folder and add a new one.
- There's no exception, even in an emergency such as malicious content: deprecate the skill; the Ops Agent team can hide it from the catalog while the change publishes. Deleting the folder wouldn't remove the versions already published.
- A path that belonged to a skill removed earlier can't be reused.
- A published version is immutable. A change to any published file, `README.md` and `images/` included, needs a higher `metadata.version`. Changes only to `evals/`, `.skilleval.yaml` or `CHANGELOG.md` need no bump.
- The version goes up one step at a time: from `3.4.0` to `3.4.1`, `3.5.0` or `4.0.0`. It never goes down.
- The step is counted from the base branch, not from your last commit, so set `metadata.version` once, at the end. Bumping again for each round of review feedback (`1.0.0` to `1.0.1`, then `1.0.2`) fails the check.
- A new skill starts at `1.0.0`.
- When the version goes up, add a `CHANGELOG.md` entry for it. A bump without one is a warning.

Connectors: a skill that a connector recommends, in the `skills:` list of a `connectors/<name>/connector.yaml`, can't be deprecated unless the same pull request removes it from that list. Each `connector.yaml`, at most 32 KiB, and `connectors/releases.yaml` must be UTF-8 YAML that every parser reads the same way, by the frontmatter's rules, except that a flow collection on one line, a `---` line at the start, `---` inside a value, and a tab inside a quoted value, block scalar or comment are allowed. A flow collection can't span lines, and an unquoted entry in one can't start with `?` or `:`, hold a `?`, or be a lone `-` that no `:` follows. [`yaml-conformance-cases.json`](.github/scripts/skill-rules/yaml-conformance-cases.json) has a case for each rule. A `connector.yaml` that isn't a mapping, or whose `skills:` isn't a list of skill names, is a warning.

The check is exact only for the base commit it ran on. Two pull requests that each pass on an older base can break the rules together, for example by both bumping a skill to the same version, so a later push to `main` can still fail. [`validate-skills-main.yml`](.github/workflows/validate-skills-main.yml) runs the check again after every push to `main` and reports such a break.

If the check is wrong about a pull request, a maintainer can add the `skip-validate-skills` label: the check still runs and reports, but it no longer blocks the merge. If the check itself breaks and blocks every pull request, an admin removes `validate-skills` from the required status checks for `main` until the fix merges, then adds it back.

Once branch protection requires it, changes under `.github/` and `tests/`, and to the root `.gitattributes`, need a code owner's approval ([`.github/CODEOWNERS`](.github/CODEOWNERS)). A separate check, `build-docs`, runs `mkdocs build --strict` on every pull request; to run it locally, in the virtual environment below, `python3 -m pip install --require-hashes -r .github/scripts/docs/requirements.txt && mkdocs build --strict`.

Run the check locally before you push. It reads your commits, not your working tree, so commit first. In a clone of a fork, add this repository as the `upstream` remote:

```bash
python3 -m venv venv && . venv/bin/activate
python3 -m pip install --require-hashes -r .github/scripts/skill-rules/requirements.txt
git remote add upstream https://github.com/aws/tools-for-devops-agent.git
git fetch upstream main
python3 .github/scripts/validate_skills.py --base-ref upstream/main
```

Before it checks any skill, the script runs the cases in [`conformance-cases.json`](.github/scripts/skill-rules/conformance-cases.json) through the same rules. When you change a rule, add or update a case for it in the same pull request; the YAML rules also have cases in [`yaml-conformance-cases.json`](.github/scripts/skill-rules/yaml-conformance-cases.json), which the unit tests run. `python3 .github/scripts/validate_skills.py --self-check-only` runs only the cases, and `python3 -m unittest discover -s tests -v` runs the check's unit tests.

#### Test Your Skill

1. Test relevant scenarios with Ops Agent, with and without skill, to understand what good looks like. Iterate several times and make changes as necessary. Make sure you test relevant functionalities. For example, if your skill is intended for Ops Agent investigations related to RDS PostgreSQL, then set up relevant AWS resources, simulate issues, and then start Ops Agent investigations and evaluate the root cause with and without skill. Another example is, if your skill is intended to generate a report using Ops Agent chat (such as EKS operations review), then set up relevant AWS resources, simulate scenarios that you expect your report to highlight, and then start Ops Agent chat and evaluate its response with and without skill. Some tips for what you should check when evaluating your skill: for investigation, evaluate the different investigation root cause parts in the "Root cause" investigation tab (root cause, key findings, gaps, evidence) for correctness and quality across multiple iterations with and without skill. For chat, evaluate the chat's final response for actionability, correctness and completeness, with and without skill. Compare with and without skill runs and iterate to see if there are improvements. In both chat and investigation, evaluate multiple iterations for output consistency (investigation root cause or chat final response).

2. Test your skill with our skill evaluation tool. This tool isn't yet published in this repo. If you're an AWS employee, please follow our internal guidelines or contact us. If you're an external contributor, please tag `@aws/tools-for-devops-agent-admins` GitHub team in your GitHub issue or PR, and we'll help you evaluate your skill. The skill evaluation tool tests skills which are intended for chat and investigation, across different types of tests: structure tests (SKILL.md format and fields format), best practices tests (SKILL.md and dir structure best practices), and functional tests (with real Ops Agent space, testing relevant parts of the investigation and chat outputs against different criteria, similar to the examples above). The tests that are done by this tool are inspired from the [Agent Skill spec](https://agentskills.io/home).

#### Eval Results Layout

**The only file you write by hand is the top-level `evals/evals.json`** — your skill's eval definitions. Everything else under `evals/` is generated by the skill evaluation tool, so run the tool as described above and commit what it wrote. Each test type gets its own subdirectory, and every run is written as a new version: a `v<N>` directory for best-practices and functional tests, and a `v<N>` suffix in the filename for structure tests. `<N>` is one or more digits (`v1`, `v12`, `v184`, ...).

This is the full shape the tool produces:

```
skills/<name>/evals/
├── evals.json                                        # YOU write this: eval definitions for the skill
├── exemptions.json                                   # optional, see "When a test type can't be run"
├── structure/
│   └── structure-tests-results-v<N>.json             # one file per run
├── best-practices/
│   └── v<N>/
│       ├── benchmark.json                            # scores for the run
│       ├── iteration-<n>/
│       │   └── best-practices-tests-results.json     # per-iteration results
│       └── cli_debug/                                # gitignored, see below
│           ├── _cli_debug_metadata.json
│           ├── cli_<nn>_<operation>_<check>.json
│           └── cli_debug_<timestamp>.log
└── functional/
    └── v<N>/
        ├── benchmark.json                            # scores for the run
        ├── evals.json                                # the evals this run executed
        ├── _metadata.json                            # gitignored; validate-skills rejects it
        └── iteration-<n>/
            └── <scenario-name>/                      # one per scenario in evals.json
                ├── with_skill/
                │   ├── functional-tests-results.json
                │   ├── outputs/
                │   │   ├── journal_records.json      # the DevOps Agent journal for this run
                │   │   ├── classified_output.json    # gitignored, see below
                │   │   └── metadata.json             # gitignored, see below
                │   └── sdk_debug/                    # gitignored, see below
                │       ├── _sdk_debug_metadata.json
                │       ├── sdk_<nn>_<Operation>.json
                │       └── level2_result.json
                └── without_skill/                    # same shape, skill disabled
```

Parts of this vary between runs and between tool versions: iteration counts differ (commonly three), scenario directory names come from your `evals.json`, and the debug directories are only written when a run captures them. Commit whatever your run produced rather than trying to match this tree exactly.

Two practical notes:

- **Commit only the last version of each test type.** The tool keeps every run it has ever done, and that adds up fast — one skill's local eval directory can reach tens of thousands of files and over a gigabyte, while the latest version of each test type is a few dozen files and a couple of megabytes.
- **Some of what the tool writes is deliberately not committed.** `skills/.gitignore` excludes `cli_debug/` and `sdk_debug/` entirely — debug traces from the evaluation tool and the SDK behind it, useful locally while you iterate but not part of the skill or its results, and containing `.log` files Ops Agent wouldn't accept in a skill upload anyway. It also excludes `outputs/classified_output.json` and `outputs/metadata.json`, which are intermediate per-iteration artifacts. `outputs/journal_records.json` **is** committed: it holds the Ops Agent journal for that run, which is the evidence of what the evaluation actually produced. Seeing the excluded files locally but not in your commit is expected.

##### The pull request check

A pull request check ([`.github/workflows/validate-skill-evals.yml`](.github/workflows/validate-skill-evals.yml)) confirms that each skill directory a PR touches carries evidence of all three test types. It deliberately verifies only the stable outer skeleton, not the full tree above, because the deeper contents vary by run and by tool version:

| Required | |
| --- | --- |
| `evals/evals.json` | must exist, unless the `functional` results are exempted (see "When a test type can't be run") |
| `evals/structure/` | at least one `structure-tests-results-v<N>.json` |
| `evals/best-practices/` | at least one **complete** `v<N>/`: `benchmark.json` **and** an `iteration-<n>/best-practices-tests-results.json` |
| `evals/functional/` | at least one **complete** `v<N>/`: `benchmark.json`, `evals.json`, **and** an `iteration-<n>/<scenario-name>/` directory holding both `with_skill/functional-tests-results.json` and `without_skill/functional-tests-results.json` |

Both halves of that last requirement have to come from the same `<scenario-name>/` directory inside the same `iteration-<n>/`, since a functional result is only meaningful as a with-skill / without-skill comparison. The iteration number and scenario name themselves are wildcards — any `iteration-<n>` and any scenario name will satisfy it.

"At least one complete" means an aborted run sitting next to a good one does no harm, but a lone aborted run won't satisfy the check — if a run died before writing its `benchmark.json`, re-run it rather than committing the partial output.

When no version qualifies, the check reports the highest-numbered one and what it lacks, on the assumption that's the run you meant to commit:

```
FAIL  my-skill (enforced)
        - `skills/my-skill/evals/functional/` has no complete `v<number>/` run (v179);
          the latest, `v179/`, is missing `benchmark.json`
```

That text comes from `.github/scripts/validate_skill_evals.py`, the script the workflow runs. You'll see it in the check's job log, as annotations on the check itself, and as a summary table on the workflow run page. You can also run it locally before pushing:

```bash
python3 .github/scripts/validate_skill_evals.py --skill <your-skill-name>
```

A failing check also puts a `needs-evals` label on the PR, which is removed automatically once the check passes. That label is written only by automation and only reflects the last result — it isn't something to add or remove by hand.

##### When a test type can't be run

Some skills genuinely can't produce results for one of the test types. The two common cases are limitations in accessing the skill evaluation tool, and skills the tool can't fully evaluate yet — its functional tests don't support every Ops Agent agent type. For those, commit an `evals/exemptions.json` naming the test type and why:

```json
{
  "functional": {
    "reason": "Functional test results could not be produced due to limitations in accessing the skill evaluation tool. Structure and best-practices results in this directory were produced by a maintainer on the author's behalf, and manual with-skill / without-skill DevOps Agent output is attached to the pull request."
  }
}
```

The exempted test type is then not checked. It's reported as a warning instead, so the check goes green while still showing what's missing and why. Keys are `structure`, `best-practices`, and `functional`.

`evals.json` isn't one of the keys, because you write it rather than the tool. It's the input to the functional tests, though — the tool reads it for that run, and the scenario directories a functional run writes are named from it — so exempting `functional` waives `evals.json` too. There's no run left for it to feed, and the check never reads the file, so requiring it would only ask for eval definitions nobody is going to execute. Exempting `structure` or `best-practices` doesn't waive it: those runs don't read it. If you've already written your definitions, commit them anyway — a maintainer running the tool later starts from them.

**Partner-managed skills.** A skill whose `SKILL.md` sets `metadata.tier: "partner-managed"` commits an `evals/exemptions.json` with this reason for all three test types, which waives `evals/evals.json` along with the results, per the rule above:

```json
{
  "structure":      { "reason": "Partner-managed skill: skill evaluation tool results aren't produced for partner-managed skills." },
  "best-practices": { "reason": "Partner-managed skill: skill evaluation tool results aren't produced for partner-managed skills." },
  "functional":     { "reason": "Partner-managed skill: skill evaluation tool results aren't produced for partner-managed skills." }
}
```

This is the standing agreement for partner-managed skills, so it needs no separate sign-off from a maintainer, and the pull request doesn't need the manual testing evidence described below: the partner tests its skill, and a maintainer checks that it installs and loads before the connector that recommends it is promoted. The `enforce-evals` label still withdraws the exemption, and then `evals.json` is required too.

Write a reason that explains the blocker and what *was* run — a future maintainer needs to know whether to revisit it. If the exemption is temporary, such as an agent type the tool will support later, say so, so it gets removed when the limitation goes away.

An exemption excuses the tool's results, not the testing itself. Still test the skill manually as described above, and include the evidence in the pull request — Ops Agent output with and without the skill, across a few iterations — so a maintainer can judge whether the skill actually works. An exemption with no supporting evidence gives a reviewer nothing to go on.

The file fails closed: invalid JSON, an unknown test type, or a missing or empty `reason` grants no exemption and is reported as a problem in its own right, so a typo can't silently waive a requirement. Because the file is part of the PR, granting an exemption goes through normal review like any other change — don't add one without agreement from a maintainer.

An exemption is a claim about what can't be produced, and a maintainer who doesn't accept the claim can reject it by adding the `enforce-evals` label to the pull request. That withdraws every exemption the PR's skills claim — each exempted type is checked as though the file weren't there, and the check's log names the reason it rejected next to the results now required.

The label is all-or-nothing for the whole pull request: it withdraws every exempted test type on every skill the PR touches, not just the claim a maintainer means to refuse. On a PR where one exemption is unfounded and another is legitimate, applying the label requires the results for both, and the legitimate one has to be settled in review — either by producing those results too, or by splitting the skills across separate PRs.

Everything below that depth is left unchecked, so `outputs/`, `_metadata.json`, `cli_debug/`, `sdk_debug/`, iteration counts, and scenario names are all free to vary, as are any extra files. The separate skill publishing check still rejects a committed `_metadata.json` and any `cli_debug/` or `sdk_debug/` folder; see "Skill Publishing Rules".

The check is rolling out gradually, so whether a violation fails the check or is only reported depends on the skill:

| Skill | Behavior |
| --- | --- |
| Doesn't exist on `main` yet — your PR adds it | Must satisfy the four requirements, or the check fails |
| Exists on `main` and already has this layout | Must keep satisfying them, or the check fails |
| Exists on `main` on the older flat `evals/` layout, and your PR **starts** moving it to this one | Must satisfy them, or the check fails — a migration has to be complete, not partial |
| Exists on `main` on the older flat `evals/` layout, and your PR leaves it there | Reported as a warning; the check passes |

So new skills need eval results, and existing skills are only held to that once someone migrates them. Migrating one is welcome in any PR — but finish it, or use an exemption for the part you can't produce. Landing half a migration and leaving the rest would fail the next person to touch that skill, for something they didn't do, which is why the third row exists.

##### Pull requests opened before this check existed

Pull requests that were already open when this check was introduced are listed by number in `PRS_PREDATING_CHECK`, in the script. Their authors tested their skills against the rules that applied when they contributed, so the check reports warnings for them and passes, even for a skill the PR adds. If yours is one of them, you don't have to produce eval results to merge — though they're welcome, and the warnings in the check's summary show what's missing.

Two things are outside that, because they aren't about producing results you were never asked for. A skill that already carries eval results on `main` still can't lose them, and a PR that ships *part* of the new layout still has to finish it or exempt the rest — the same rule as the third row of the table above, for the same reason.

A maintainer can still hold one of these pull requests to the full requirement, by adding the `enforce-evals` label to it. That makes every skill the PR touches enforced, the same as for a new skill, and it withdraws any exemptions those skills claim, as described above — otherwise a PR exempting all three test types would stay green whatever the label said, since an exemption removes the very violations that enforcement decides the severity of. It applies to any pull request rather than only the listed ones. Adding it re-runs the check straight away. It stays on the PR once applied, so the requirement doesn't lapse on the next push — which is why it's a separate label from `needs-evals`, the one automation clears whenever the check passes.

The list is a one-off for the transition and shrinks as those pull requests close. It'll be deleted once they're all closed.

#### Keeping a Skill Fresh

Skills reference AWS APIs, thresholds, and documentation that drift over time. A scheduled workflow ([`.github/workflows/skill-staleness-reminder.yml`](.github/workflows/skill-staleness-reminder.yml)) runs on the 1st of every other month and, for any skill whose `skills/<name>/` directory has had no commit in the last 60 days, opens a `skill-freshness` issue. Each new issue is assigned to a random repository maintainer to triage, and the issue body lists the skill's `SKILL.md` frontmatter `author` so the maintainer can reassign to the skill owner to verify.

If an issue lands with you, verify the skill against the checklist in it. When it's still accurate, bump the patch version in `SKILL.md` and add a `CHANGELOG.md` line noting the review — any commit touching the skill directory resets the clock and stops the reminder next cycle.

### Custom Agents

#### Test Your Custom Agent

Test relevant scenarios with and without the custom agent, multiple times. Focus on quality and consistency of the output, compared to asking Ops Agent the same question using chat. When checking consistency, the output doesn't have to be the same verbatim - focus on the substance

## Domain SME Sign-Off

**Every tool contribution needs a named subject-matter expert, other than the
author, to review it for technical correctness and say so in the pull request.**
It is the one required item a maintainer cannot do for you.

Maintainers review what is reviewable from the repository: layout, the publishing
rules, the eval evidence, whether the content is safe to publish, and whether the
tool fits the catalog. What they cannot do, across every AWS service this
repository covers, is tell you that an OpenSearch shard-count threshold is right,
that an EKS upgrade order is safe, or that an RDS failover procedure matches how
the service actually behaves. A skill that is well-formed and confidently wrong is
worse than no skill, because the agent will act on it during an incident. The SME
is the only check on that, which is why a PR waits for one.

### Who qualifies

Someone with hands-on operational experience of the service or domain the tool
covers, who did not write it. They do not need to be a maintainer of this
repository, and they do not need to be an AWS employee. A colleague who runs the
service in production, the service team itself, or a specialist from your own
organisation all count.

What does not count: the author, a reviewer who checked only spelling and
structure, or an unnamed group. "Reviewed internally" is not a sign-off, because a
future maintainer reading the PR cannot tell what was checked or by whom.

### How to record it

The SME needs to leave something in the pull request that names what they
verified. Either is fine:

- A **GitHub review** on the PR, approving it, with a line on what they checked.
- A **comment** on the PR saying they reviewed it and what they looked at —
  useful when the SME has no write access to the repository.

Then tick the box. The box is what the checklist check reads; a note beside an
unticked box does not clear it, so a PR whose description says "SME review
pending" stays on hold whatever the prose says.

**An SME sign-off is not the same as the approving review the branch requires.**
`main` requires one approving review from a maintainer before a PR can merge.
That is a separate gate, about whether the change should land in this repository
at all. An SME who is not a maintainer satisfies the checklist item without
satisfying branch protection, and a maintainer approving on structure does not
satisfy the checklist item. A PR usually needs both, from different people.

### If you cannot find one

Say so, and ask — do not tick the box and do not leave it pending indefinitely.
Raise it in your [tool request issue](https://github.com/aws/tools-for-devops-agent/issues/new?template=community-request.yml),
or comment on the PR asking a maintainer to help route it. Maintainers can often
reach the relevant service team or an internal specialist. A PR held up on a
sign-off nobody has been asked for is the most common reason a good contribution
stalls.

The one exception is a change that alters no technical claim — a typo, a link, a
label renamed across many skills. Mark the item `n/a:` with that reason, as
described under "The Pull Request Checklist", and the reviewer judges whether it
holds. A new tool, or any change to what a tool tells the agent to do, still
needs the sign-off.

## Redacting AWS Identifiers

**Redact your own AWS identifiers before you commit.** This repository is public, and a commit is permanent: once an account ID, an ARN or an instance ID is on `main` it is in the history for good, and deleting it in a later commit does not remove it. Redacting is yours to do. Two pieces of tooling help — the skill evaluation tool's redaction pass, and the pull request check described in the next section — and neither covers everything.

Replace, in every file you add or change:

| Identifier | Replace with |
| --- | --- |
| An AWS account ID | `123456789012` or `111122223333`, the AWS documentation example accounts |
| An ARN | the whole ARN, not only its account field. An ARN also carries a region, a service and a resource name, so blanking the account leaves most of it standing. Rewrite it with an example account and a generic resource name: `arn:aws:eks:us-east-1:123456789012:cluster/example-cluster` |
| An EC2 instance ID | `i-0123456789abcdef0` |
| An access key ID | `AKIAIOSFODNN7EXAMPLE`, the AWS documentation example. **Rotate the key as well.** A key ID published on a branch, even briefly, is a key ID that has been exposed, and redacting the line afterwards does not undo that |
| An IAM unique ID (`AROA…`, `AIDA…`, `AGPA…`, `ANPA…`, `ANVA…`, `AIPA…`) | a generic stand-in of the same shape, and remove any session name written after it — in `AROA…:<session>` that name is often an employee alias |
| An AWS Organizations ID | `o-exampleorgid` |
| Any other real resource name | something plainly generic. A cluster name, an S3 bucket name, a database identifier, a stack name and a role name each describe your environment to a reader, and none of them is something automation can tell apart from an example |

Where real identifiers tend to arrive:

1. **A hand-written eval prompt in `evals.json`.** You write the prompt, so no tool ever rewrites it. A prompt naming the cluster you tested against publishes that cluster's ARN.
2. **Agent output recorded by the skill evaluation tool**, in three files per run: `journal_records.json` holds the Ops Agent journal, `benchmark.json` holds the scores and the output they were scored on, and each scenario's `functional-tests-results.json` quotes the output again as the evidence for every assertion it judged. All three are where the tool's redaction does most of its work, and where anything it misses ends up. The same identifier usually appears in more than one of them, so check each rather than fixing the journal and assuming the rest followed.
3. **Anything pasted from the console, the CLI or a support case** into a skill, a reference document, a README or a pull request description.
4. **Example IAM policies and CloudFormation snippets** in documentation, which carry ARNs by nature.

### Why the tooling is not enough

**The skill evaluation tool's redaction pass rewrites the agent's own output, and only that.** It replaces an account ID with `012345678901`, an instance ID with `i-1234567890abcdef0`, an access key ID with `AKIAIOSFODNN7EXAMPLE`, an IAM unique ID with a short `…EXAMPLE` form, an organization ID with `o-exampleorgid` and an ARN with `[redacted ARN]`, adding `_1`, `_2` and so on to tell two different originals apart. It also rewrites email addresses and internal Amazon hostnames, which the pull request check deliberately leaves alone. Three things it does not reach:

- A file it did not write. Your hand-written `evals.json` prompt is untouched, and so is the run metadata the harness writes at the root of each functional version directory — `_metadata.json`, whose CloudFormation stack ARNs name the account the evaluation ran in. That file is gitignored for this reason, so a fresh run no longer carries it into the repository.
- An account that is not the one the run operated in. A third-party account appearing inside a returned API payload has been observed passing through unredacted while the operating account in the same sentence was replaced.
- Anything outside an eval run.

**The check only reports an account ID when something proves it is one**, which is what keeps it quiet about the twelve-digit numbers that are not accounts. The cost is two gaps, both described in the next section: an account ID written only as prose in a file that is not a journal is proved by nothing and goes unreported, and an ARN using a placeholder syntax the check cannot parse takes the account beside it down with it. An ARN with no account field is not reported at all, deliberately.

So a green check means nothing was proved, not that nothing is there. Read your own diff before you push, and look hardest at what you pasted rather than at what you wrote.

## Scanning for AWS Identifiers

A pull request check ([`.github/workflows/scan-aws-identifiers.yml`](.github/workflows/scan-aws-identifiers.yml)) looks for unredacted AWS identifiers in what your pull request adds — an account ID, an EC2 instance ID, an access key ID, an IAM unique ID or an AWS Organizations ID. Any of them committed here names a real resource in a real account, and once it's on `main` it's in the public history for good. It applies to every file in the repository, not just to skills. The same check also reports one word this repository avoids; see "Words this repository avoids" below.

**Twelve digits on their own are not an account ID.** Measured across the open pull requests in this repository, 54% of the twelve-digit runs on their added lines named no account at all, in four shapes: a `YYYYMMDDHHMM` datestamp used as a resource-name suffix, the fractional digits of a decimal, the integer part of a decimal, and a zero-padded counter. A twelve-digit run inside a longer hexadecimal resource ID, such as an ENI ID, is a fifth. So the check only reports an account ID when something proves it is one, and it works in two passes.

**Pass one gathers evidence and reports nothing.** Three places put a value where only an account ID sits:

| Source | What it looks like |
| --- | --- |
| The account field of an [ARN](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference-arns.html) | the fifth colon-separated field, as in `arn:aws:iam::123456789012:role/Example`. A `*` in the partition, service or region field is read the same way, so an IAM policy resource such as `arn:aws:logs:*:123456789012:log-group:/aws/lambda/x:*` still proves its account |
| An object key inside the `text` field of a `tool_summary` block's tool result, in a `journal_records.json` file | `text` holds JSON as a string, and Ops Agent keys a per-account AWS API result by account ID, so the key itself is the account: `"text": "{\"123456789012\": {\"DBInstances\": []}}"` |
| The value of an `aws_account_id` field, in a `journal_records.json` file | `"aws_account_id": "123456789012"`, in a recorded tool input or in agent prose |

The two journal sources read fields of the Ops Agent journal schema, which is why they're read only in a file named `journal_records.json` — the same names elsewhere mean something else. Other spellings an API response or a person might use, `AccountId` and `accountId` among them, are deliberately not read.

Pass one reads every file your pull request changes, whole, not just the added lines. So an account ID you write bare on an added line is still caught when the ARN that proves it sits in a part of the file you never touched.

**Pass two reports, and only on the lines your pull request adds:**

| Reported | Detail |
| --- | --- |
| An ARN whose account field holds a twelve-digit value that isn't allowlisted | the finding is the **whole ARN**, not the account segment — blanking that one field would leave the region, the service and the resource name in place, and a surviving copy of the account ID elsewhere in the file would be enough to rebuild the ARN, so the remedy is to remove the ARN |
| Any occurrence of an account ID pass one proved | anywhere on an added line, in any file type, which is what catches the same account written bare in prose |
| An EC2 instance ID | `i-` followed by either eight hexadecimal characters (the old form) or seventeen (the current one), case-insensitive |
| An access key ID | `AKIA` for a long-term key or `ASIA` for a temporary one, plus sixteen uppercase alphanumerics. The secret key that goes with it isn't matched: forty characters of base64 have no shape to recognise, so a pattern for it would flag every hash in the repository |
| An IAM unique ID | `AROA` (role), `AIDA` (user), `AGPA` (group), `ANPA` / `ANVA` (managed policy, policy version) or `AIPA` (instance profile), plus sixteen or more uppercase alphanumerics. A session name after it, as in `AROA…:<session>`, is part of the finding, because that name is frequently an employee alias |
| An AWS Organizations ID | `o-` plus ten to thirty-two lowercase alphanumerics. The `o-` has to start a token, so a hyphenated name that merely contains one isn't reported |

Those four need no evidence pass: their prefix and length are the proof. They're the same four the skill evaluation tool redacts from eval artifacts, so a value its redaction misses is still caught on the way in.

**An ARN with no account field isn't reported.** `arn:aws:s3:::my-internal-bucket` and `arn:aws:iam::aws:policy/ReadOnlyAccess` name no account, and there's no reliable way to tell a real bucket from an example one — anybody may own `arn:aws:s3:::my-internal-bucket` or `arn:aws:s3:::example-bucket`, so reporting them would be noise. Redacting a real S3 bucket ARN is yours to do, and catching one is a human reviewer's.

**Two gaps, so a passing check isn't mistaken for a guarantee.** An account ID that appears only as prose in a file that isn't a journal — "the cluster in account 123456789012", with no ARN anywhere in that file — is proved by none of the three sources and isn't reported. And an ARN is only read when the check can line its fields up, which it can do for a wildcard (`arn:aws:logs:*:123456789012:log-group:x`) and for a CloudFormation `${...}` expression (`arn:aws:lambda:${AWS::Region}:123456789012:layer:X`), but not for another placeholder syntax in a field before the resource — `{Region}`, `<region>`, `%REGION%` — where the whole ARN fails to parse and an account standing beside one goes unreported. If you know a value is real, redact it whether or not the check flags it.

When you write an example ARN in documentation, use `123456789012` or `111122223333`. Both are allowlisted, so an ARN naming either is never reported.

**Only the lines your pull request adds are reported on.** Removed lines, context lines, and lines you didn't touch are all ignored. That's deliberate: `main` already carries real identifiers in committed eval results and in example ARNs, so reporting on whole files would fail you for content you never wrote, and the only way to go green would be to clean up someone else's lines. Renames are detected too, so moving a file that already contains identifiers adds no lines and reports nothing.

The redaction placeholders the skill evaluation tool writes — `012345678901` for an account ID, `i-1234567890abcdef0` for an instance ID, `AKIAIOSFODNN7EXAMPLE` and `ASIAIOSFODNN7EXAMPLE` for an access key ID, and `o-exampleorgid` for an organization ID — are allowlisted already, with or without the `_N` suffix the tool adds to tell two different originals apart. Its placeholder for an IAM unique ID is too short to match the pattern, so it needs no entry.

### Words this repository avoids

One word is reported on an added line and in a file path, in any mix of upper and lower case and with or without a trailing `s`: `war`. <!-- aws-term-ok: the rule has to name the word it reports -->

**The reason is inclusiveness, not terminology.** This repository is public, and the word reads very differently to a contributor or reader living through what it names than it does to whoever typed it. Use another word, which there always is: `WAFR` where it abbreviates the Well-Architected Framework Review — the abbreviation the AWS style guide requires in any case — and `incident room` where it names an incident room.

**Hyphens and underscores are word boundaries, so a name built out of it is reported like a sentence containing it** — an eval scenario directory, an AgentCore runtime name, a bucket name. A longer word that merely contains the letters is not: `software`, `warning` and `forward` are left alone.

**This is also the only rule applied to file paths**, over the paths your pull request introduces: a new file, or the target of a rename. A directory name is published with the repository and read by anyone browsing it, and your pull request is the one that can still rename it cheaply. Only introduced paths, though: if a file already on `main` sits in a directory whose name carries the word, a pull request that edits a line inside that file reports nothing. It didn't choose the name, so the name is backlog for a separate cleanup, exactly like the identifiers already on `main`. A path finding is anchored to line 1 of the file and its kind says it's about the path, so it doesn't read as a claim about what line 1 contains.

One more thing to know: a word split across two lines isn't reported, since the check reads one line at a time.

### Resolving a finding

Three routes, and the first one is usually right:

1. **Redact the value.** Replace it with one of the placeholders above, or with an obvious stand-in. For an ARN finding, remove the whole ARN rather than emptying its account field: the rest of the ARN still names a real resource, and the account ID is likely written somewhere else in the same file.

2. **Add it to the allowlist**, if the value is genuinely safe to publish — an AWS documentation example, or an AWS-owned account such as the one that publishes a public Lambda layer. Add it to [`.github/aws-identifier-allowlist.json`](.github/aws-identifier-allowlist.json) with a reason, which is mandatory and is what a reviewer judges the entry on:

   ```json
   {
     "account_ids": {
       "123456789012": "AWS documentation example account ID"
     },
     "instance_ids": {
       "i-0123456789abcdef0": "AWS documentation example instance ID"
     },
     "access_key_ids": {},
     "iam_unique_ids": {},
     "organization_ids": {}
   }
   ```

   There's one object per identifier kind and all five must be present, an empty one included: a missing key is a broken file rather than an empty allowance, so a typo in a key name fails the check instead of quietly granting nothing. An entry also has to match the pattern for its kind, which catches an identifier filed under the wrong one. The file fails closed: invalid JSON, a missing key, or a blank reason grants nothing at all and fails the check, rather than silently waiving an entry. This is also the only route for JSON files, which have no comment syntax. An allowlisted account ID is dropped from the proven set, which silences both the bare occurrences of it and any ARN that names it.

3. **Mark the line**, where the value belongs in place and an allowlist entry would be too broad — a value that only makes sense in the one line it's on. Put an `aws-id-ok: <reason>` comment on it:

   ```yaml
   AccountId: "123456789012" # aws-id-ok: placeholder in a template parameter default
   ```

   The marker is honored in `.md`, `.yaml`, `.yml`, `.py`, `.sh`, `.ts`, `.js`, `.html`, `.htm`, and `.xml` files. A bare `aws-id-ok` with no reason still suppresses the line, but the check reports a warning asking for one.

A word finding has only this third route, spelled `aws-term-ok: <reason>` and honored in the same file types:

```markdown
Reported: `WAR`. <!-- aws-term-ok: this line documents the rule, so it has to name the word -->
```

The allowlist deliberately doesn't reach the word rule. An identifier can be safe to publish everywhere; the word is avoided everywhere, and the only line that needs the marker is one that has to name the word — the table above, or the scanner's own pattern. **Output a tool wrote is not an exception.** An eval journal is a file in the repository like any other, and you can edit it exactly as you would redact an identifier out of it. The two markers are separate, so a line carrying the word doesn't also become a free pass for an account ID on it.

Two places a marker can't reach, where renaming is the only route. **A path** has no line to carry a comment, so rename the file or directory; an eval scenario directory is named from the scenario in `evals.json`, so rename it there and move the directory to match. **Recorded agent output** is JSON, which has no comment syntax, so a resource name carrying the word has to be rewritten the way an identifier is redacted — or renamed in the evaluation account and the run repeated.

### Running it locally

```bash
python3 .github/scripts/scan_aws_identifiers.py --base-ref origin/main --head-ref HEAD
```

Findings are printed as `FOUND <file>:<line> <kind> <value>`, where the kind is `ARN naming an AWS account`, `AWS account ID`, `EC2 instance ID`, `AWS access key ID`, `IAM unique ID`, `AWS Organizations ID` or `word to avoid`. In the check's log they also appear as annotations on the pull request diff and as a summary table on the workflow run page. The run also reports how many account IDs pass one proved, which is the quickest way to see why a value was or wasn't picked up.

`--self-check` runs the scanner's own cases over both passes — ARN parsing, the two journal sources, the occurrence search, each self-evidencing identifier beside a lookalike of it, the avoided word beside the review name it abbreviates, the paths a pull request introduces, and the two markers against each other on one line — and confirms every allowlist entry is suppressed in both its bare and `_N`-suffixed forms.

The exit code tells the two failure modes apart: `1` means identifiers were found, `2` means the scan couldn't be trusted — a malformed allowlist, or a diff it couldn't read.

### The label

A failing check puts a `needs-id-redact` label on the pull request, which is removed automatically once the check passes. That label is written only by automation and only reflects the last result — it isn't something to add or remove by hand.

NOTE: a red check does not block merging on its own. An admin must add the job's name (`scan-aws-identifiers`) to the required status checks for `main` in branch protection. Until then this check is advisory.

## The Pull Request Checklist

The pull request template carries a set of required items, and a check
([`.github/workflows/validate-pr-checklist.yml`](.github/workflows/validate-pr-checklist.yml))
reads your PR description and fails when a required box is unchecked. A failing
check puts a `needs-checklist` label on the PR and a comment pointing to what is
outstanding. A PR carrying that label is on hold and is not reviewed until it
clears.

Nothing about this check judges your tool. It checks that the work the template
asks for has been done and said to have been done.

### Which items apply to your PR

Scope comes from the **files the PR changes**, not from the "Type of change"
boxes — those are for a human reader, and "Update to an existing skill, agent, or
MCP server" names three types at once, so they cannot decide it.

| Your PR changes | Items enforced |
| --- | --- |
| Nothing under `skills/`, `mcp/` or `custom-agents/` | Only the two items that apply to every contribution, in Required before review and License confirmation: no internal-only content, and the licence confirmation |
| Anything under `skills/` | Every item in Required before review, Security and safety, License confirmation, and the Skills section |
| Anything under `mcp/` | The same, with the MCP servers section instead of Skills |
| Anything under `custom-agents/` | The same, with the Custom agents section |
| Anything in a `connectors/<name>/` directory | The two items that apply to every contribution and the Connectors section's terms box, and a `contact_email` and `tier: partner-managed` in each changed `connector.yaml` (see [Partner Connectors](#partner-connectors)) |

So a PR that only edits `CONTRIBUTING.md` or a workflow is not asked for a README,
a CHANGELOG or an SME sign-off, because none of it means anything for that change.
A PR touching more than one tool directory is held to each of their sections.

Eval evidence is **not** re-checked here. `validate-skill-evals` already gates
that, and the two checks are independent — the checklist item is about whether you
included the evidence, and the eval check is about whether the evidence is there
and well-formed.

### When an item genuinely does not apply

Inside a tool contribution an individual item can still be moot — an MCP server
with no IAM to scope, say. Write `n/a:` and a reason on the item instead of
ticking it:

```markdown
- [ ] **Least-privilege IAM** — n/a: this server calls no AWS APIs, only the vendor's HTTPS endpoint with a customer-supplied token.
```

The item is then treated as met, and the reason stays in the description where a
reviewer can judge it.

Two things about the form. A bare `n/a` with no reason does not count — the reason
is the part being judged. And **it has to be on the same line as the checkbox**:
the check reads line by line, so a reason wrapped onto the next line leaves the
box looking plainly unchecked. Keep the item on one line however long it gets.

Three items can never be waived this way:

- **no internal-only or proprietary content**, because this repository is public
  and the claim is about every file in the PR
- the **licence confirmation**, which is a statement only you can make
- the **partner terms acceptance** on a connector PR, which only the partner can
  give (see [Partner Connectors](#partner-connectors))

Use the escape rather than either of the alternatives. Ticking something untrue is
caught at review and sends the PR back. Deleting the line is worse: the check
treats a missing required section as unmet and names it, precisely so that
removing an inconvenient item is not a way past it.

### The labels

| Label | Who sets it | Meaning |
| --- | --- | --- |
| `needs-checklist` | automation only | The last run found required items unmet. Removed automatically when the check passes. Not something to add or remove by hand |
| `enforce-checklist` | a maintainer | Requires the checklist on a pull request that would otherwise be exempt because it predates the check. Stays once applied, so the requirement does not lapse on the next push |

### What is not enforced

Three cases report their findings in the check's step summary and pass:

- **A draft pull request.** A draft is not submitted for review, which is what the
  checklist gates. Marking it ready for review re-runs the check and enforces it
  from then on, so nothing is lost by the check staying quiet until you say ready.
- **A pull request opened by a bot.** Dependabot and similar write their own
  description and never carry the template.
- **A pull request opened before this check existed**, meaning before
  `2026-10-13T07:33:08Z`, when the template's review gates reached `main`. Those
  authors contributed against the template as it stood at the time, so the check
  reports warnings rather than failing. The cutoff is the moment the gated
  template became visible to contributors rather than the day this check merged,
  so a PR opened in between is enforced — its author had the checklist in front of
  them. A maintainer can hold one of these to the full requirement with
  `enforce-checklist`.

### Seeing the result

The check's summary on the workflow run page lists every item it found unmet,
which applied and why, and anything you marked `n/a:` with its reason — including
for the cases above that pass. The comment on the PR links to that summary rather
than repeating it, so the bot never posts text taken from a PR description.

If the check itself cannot run — a failed fetch, say — it fails saying so, and
leaves the label and comment as they were: nothing was concluded about your PR.

The check runs on the PR being opened, edited, pushed to, reopened, marked ready
for review, labelled, and unlabelled. Ticking a box edits the description, so the check
re-runs and clears on its own; there is nothing to ask a maintainer to re-trigger.

## Partner Connectors

A connector lists a partner's MCP server in AWS Ops Agent. Before its
connector merges, the partner accepts the
[AWS DevOps Agent Partner Connector Terms and Conditions](connectors/TERMS.md) by
ticking the box in the pull request template's Connectors section, and names a
corporate work email address in `contact_email` in its `connector.yaml`, where AWS
can reach it about the connector, including security notices. Every pull request
that changes a `connectors/<name>/` directory carries the box, and the
[checklist check](#the-pull-request-checklist) fails if the box is unticked or
`contact_email` is missing.

The partner opens its own pull request, from the account of someone who can
accept the terms for the company. If an AWS Solutions Architect opens one for a
partner, as an exception, they link the partner's written authorization in the
pull request description, and a maintainer approves the exception before review.
A partner whose connector merged before the terms existed accepts them, and adds
`contact_email`, in a new pull request.

`tier` is the badge customers see next to a connector, so a partner's connector
declares `tier: partner-managed`. Only a connector that an AWS team builds and
supports may declare `aws-managed`, and it needs an entry in the AWS ownership
record, [`.github/aws-managed-connectors.json`](.github/aws-managed-connectors.json),
which maps each such connector's name to its owning AWS team. The checklist check
fails a pull request whose changed `connector.yaml` declares any other tier, or a
tier it cannot read as a single top-level line, unless the record on `main` lists
that connector. It reads the record from `main`, not from the pull request, so a
maintainer adds an entry in its own pull request first; that file is under
`/.github/`, which code owners approve. The check also fails a pull request that is
otherwise only reported on, such as one a bot opened, except a draft.

The box names the version of the terms, the date at the end of `TERMS.md`, so
each pull request records the version its partner accepted. One acceptance covers
every later contribution from that partner, connector and skills alike, and a
pull request that removes a connector needs no `contact_email`. A connector is a
definition, not a tool, so no other checklist item applies unless the pull request
also changes a skill.

A pull request that changes a partner-managed skill, one whose `SKILL.md` sets
`metadata.tier: "partner-managed"` on `main` or in the pull request, needs an
approving review of its latest commit from a code owner of `/connectors/`
([`.github/CODEOWNERS`](.github/CODEOWNERS)). Until then the
`check-partner-skill-approval` check fails. An approval of an earlier commit doesn't
count, so a push after the approval needs a new one. A review doesn't start the
check again, so after the approval a maintainer re-runs the job. The check is
advisory until an admin adds it to the required status checks for `main`.

**Revising the terms (maintainers).** AWS Legal approves the new text and updates
its record of the terms. One pull request then updates `TERMS.md`, its
`Date last updated`, and the version named in the pull request template's terms
box; a test fails if the two dates differ. Partners already listed don't accept
again: under Section 6(b) of the terms, continuing to list a connector after a
revision is posted accepts it.

## Reporting Bugs/Feature Requests

We welcome you to use the GitHub issue tracker to report bugs or suggest features.

When filing an issue, please check existing open, or recently closed, issues to make sure somebody else hasn't already
reported the issue. Please try to include as much information as you can. Details like these are incredibly useful:

* A reproducible test case or series of steps
* The version of our code being used
* Any modifications you've made relevant to the bug
* Anything unusual about your environment or deployment


## Contributing via Pull Requests
Contributions via pull requests are much appreciated. Before sending us a pull request, please ensure that:

1. You are working against the latest source on the *main* branch.
2. You check existing open, and recently merged, pull requests to make sure someone else hasn't addressed the problem already.
3. You open an issue to discuss any significant work - we would hate for your time to be wasted.

To send us a pull request, please:

1. Fork the repository.
2. Modify the source; please focus on the specific change you are contributing. If you also reformat all the code, it will be hard for us to focus on your change.
3. Ensure local tests pass.
4. Commit to your fork using clear commit messages.
5. Send us a pull request, answering any default questions in the pull request interface.
6. Pay attention to any automated CI failures reported in the pull request, and stay involved in the conversation.

GitHub provides additional documentation on [forking a repository](https://help.github.com/articles/fork-a-repo/) and
[creating a pull request](https://help.github.com/articles/creating-a-pull-request/).


## Finding contributions to work on
Looking at the existing issues is a great way to find something to contribute on. As our projects, by default, use the default GitHub issue labels (enhancement/bug/duplicate/help wanted/invalid/question/wontfix), looking at any 'help wanted' issues is a great place to start.


## Code of Conduct
This project has adopted the [Amazon Open Source Code of Conduct](https://aws.github.io/code-of-conduct).
For more information see the [Code of Conduct FAQ](https://aws.github.io/code-of-conduct-faq) or contact
opensource-codeofconduct@amazon.com with any additional questions or comments.


## Security issue notifications
If you discover a potential security issue in this project we ask that you notify AWS/Amazon Security via our [vulnerability reporting page](https://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public github issue.


## Licensing

See the [LICENSE](LICENSE) file for our project's licensing. We will ask you to confirm the licensing of your contribution.

By submitting this pull request, I confirm that my contribution is made under the terms of the Apache License 2.0.
