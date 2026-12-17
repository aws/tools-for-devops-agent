# Connectors

A connector is the definition of an MCP server that a partner hosts, for customers to add to AWS Ops Agent (formerly AWS DevOps Agent). Unlike `mcp/`, which holds servers you deploy in your own account, a connector holds no code: each lives in `connectors/<name>/` as a `connector.yaml`, a `logo.svg`, an optional `logo-dark.svg` for dark themes and a `README.md` setup guide.

This page is the guide for partners who host an MCP server and want it listed as a connector in the Ops Agent console. Listing a connector requires accepting the [AWS DevOps Agent Partner Connector Terms and Conditions](TERMS.md) in your pull request (Section 3).

| Path | Contents |
|---|---|
| [`schema/v1/connector.schema.json`](schema/v1/connector.schema.json) | JSON Schema (2020-12) for `connector.yaml` with `schema_version: 1` |
| [`schema/v1/releases.schema.json`](schema/v1/releases.schema.json) | JSON Schema for `releases.yaml` |
| [`schema/v1/published-files.json`](schema/v1/published-files.json) | The files a connector directory may contain. Every one is published |
| [`releases.yaml`](releases.yaml) | Per connector, the version production serves. Changed by maintainers only |
| [`TERMS.md`](TERMS.md) | The AWS DevOps Agent Partner Connector Terms and Conditions, which a partner accepts in its connector's pull request |

## Checks on a connector pull request

Two kinds of check read your pull request:

- **This repository's checks** run on every pull request: [`validate-pr-checklist`](../.github/workflows/validate-pr-checklist.yml) (the template's boxes, `contact_email` and `tier`), [`check-partner-maintainers`](../.github/workflows/check-partner-maintainers.yml) (who may change the connector), [`validate-skills`](../.github/workflows/validate-skills.yml) (skills, and plain YAML in `connector.yaml`), [`build-docs`](../.github/workflows/build-docs.yml) (your README and logos on the catalog site) and [`check-partner-skill-approval`](../.github/workflows/check-partner-skill-approval.yml) (a maintainer's approval of a partner-managed skill).
- **The catalog check** is run by an Ops Agent maintainer on your pull request. It validates `connector.yaml` against the [schema](schema/v1/connector.schema.json), applies the rules that need more than one field, such as unique labels, and checks your logos and trigger templates. It isn't part of this repository's CI.

## 1. What a connector is

A connector is a short definition of your hosted MCP server: where it lives, how a customer authenticates to it, and, optionally, how your alerts open an investigation. You submit it as a pull request to this repository. Once it is reviewed and tested, customers find it in the console under **Add a capability**, pick it, enter their own credentials, and connect, with no custom code on either side.

You do not deploy anything to AWS. Your MCP server stays where it is, and the customer's credentials go only to the URLs your definition lists. You run and secure it (Section 2).

## 2. Responsibility Model

A connector lets AWS Ops Agent customers connect to your MCP server without custom code. AWS lists the connector and checks its definition. AWS does not operate or security-review your server, and the console tells customers they are connecting to a server you run. This section summarizes your responsibilities; the binding ones are in the [Terms and Conditions](TERMS.md).

**You are responsible for:**

- **Your server.** Its security, availability and performance, fixing its vulnerabilities, and responding to incidents.
- **Customer data you receive.** Tool calls carry data from the customer's investigations. You handle it under your own terms with the customer.
- **An accurate definition.** Endpoints, token URLs, auth and links stay current. Change them with a new version before your service changes, never after.
- **Accurate tool annotations.** Customers see a suggested classification for each tool, taken from its MCP annotations.
- **Notice of material tool changes**, such as a read-only tool that starts writing, before you ship it.
- **Your skills.** They must be accurate and must not tell the agent to send data anywhere the customer did not choose.
- **Support** for your product, through the `support_url` you publish.
- **Current contacts and domain proof.** Keep `contact_email`, `maintainers` and your DNS TXT record current, and confirm them when we ask once a year.
- **Telling us about a security incident** affecting your server or customer credentials, by email to aws-ops-agent-partner-connectors@amazon.com from any address at your company. We reply to your `contact_email`.

**AWS is responsible for** checking your definition, so credentials go only to the URLs it lists, storing and protecting customer credentials, and running the review and publishing path. AWS may remove a connector, or block any tool your server exposes through it, at any time and for any reason, without prior notice (Section 1(f) of the [Terms and Conditions](TERMS.md)).

**The customer is responsible for** choosing to connect, the credentials and their scope, which tools to enable, which tools need approval, and the actions they approve.

## 3. What goes in the pull request

One pull request adds two directories:

```
connectors/<your-name>/
├── connector.yaml     # the definition (Section 4)
├── logo.svg           # the tile's logo (Section 5)
├── logo-dark.svg      # optional: the logo for dark themes (Section 5)
└── README.md          # the setup steps inside your product (Section 5)
skills/<your-product>-<skill>/
├── SKILL.md           # optional but recommended: how the agent should use your tools (Section 6)
└── evals/
    └── exemptions.json  # required with a skill: the standard partner-managed exemption (Section 6)
```

Nothing else goes in a connector directory ([`published-files.json`](schema/v1/published-files.json)). `<your-name>` is lowercase letters, digits and single hyphens, 1 to 64 characters, for example `acme-observability`, and cannot be `index`. It is permanent: it can never be renamed after merge.

Open the pull request yourself, from the account of someone who can accept the [AWS DevOps Agent Partner Connector Terms and Conditions](TERMS.md) for your company. That account must be one of the GitHub users in your connector's `maintainers`. If an AWS Solutions Architect opens the pull request for you, as an exception, they link your written authorization in its description, and a maintainer approves the exception before review. If your connector merged before the terms were published, accept them in a follow-up pull request that also adds `contact_email` and raises `version`; your connector is promoted to production only after it merges.

The `validate-pr-checklist` check reads the boxes in the [pull request template](../.github/PULL_REQUEST_TEMPLATE.md). Every pull request ticks the box confirming it has no internal-only or proprietary content, and the box confirming your contribution is made under the Apache License 2.0, which covers every file in the pull request. A pull request that changes your connector's directory also ticks the box accepting those terms on your company's behalf, which names the version you accept (the date at the end of the terms). None of these three can be marked n/a. Tick the terms box again on every later pull request that changes your connector's directory, because the check fails until it is ticked. A pull request that changes only a skill doesn't need it.

A pull request that adds or changes a skill must also complete every box in the Required before review, Security and safety, and Skills sections. Tick each one, or write `n/a:` and a reason on the same line, such as `n/a: partner-managed skill, standard exemption committed`. A skill also needs a sign-off in the pull request from a named expert other than its author, who may work at your company (see "Domain SME Sign-Off" in [CONTRIBUTING.md](../CONTRIBUTING.md#domain-sme-sign-off)).

## 4. `connector.yaml`

Every field, in order. The [schema](schema/v1/connector.schema.json) rejects unknown keys, so a typo fails the catalog check rather than being ignored.

```yaml
schema_version: 1
# Equals the directory name. Permanent
name: <your-name>
# Strict MAJOR.MINOR.PATCH, at most 32 characters, each part at most 10 digits. Start at 1.0.0 (Section 8 explains when to bump)
version: 1.0.0
# Shown on the tile
title: <at most 64 characters>
vendor: <your company, at most 128>
description: <one line, at most 200>
# One or more of: cloud, telemetry, pipeline, communication, devops, security, in any order. More categories will be added
categories: [telemetry]
# partner-managed: you run and support the server. Shown as a badge. Any other value fails the check
tier: partner-managed
type: mcp
mcp:
  # Either one endpoint, or a list of regional endpoints (not both)
  endpoint: <https URL>
  endpoints:
    # One entry per region or site, labelled the way your customers know it. 1 to 20
    - { label: <at most 32>, endpoint: <https URL> }
  # How a customer can authenticate to your server: 1 to 4 options, at most one of each type in
  # "Choosing an auth type", offered in this order with the first as the default. Each takes only its own fields
  auth:
    - type: api_key
      headers:
        - { header: Authorization, label: API key, prefix: "Bearer " }
  # Optional: when each customer has their own URL, such as https://<instance>.yourproduct.com, or runs the server
  # themselves. The console asks the customer for each value and fills it in wherever you write {{config.<name>}}
  config:
    # name starts with a lowercase letter, then lowercase letters, digits or _, with no -
    - { name: <name>, label: <at most 64>, pattern: "^[a-z0-9-]{1,63}$" }
# Optional: skills in skills/ the console offers after the customer connects
skills: [<your-product>-<skill>]
# Optional: lets your alerts open an Ops Agent investigation (Section 7)
triggers:
  # Optional, api_key when absent: how your product authenticates to the webhook. hmac only if it can sign with HMAC-SHA256
  auth: <api_key | hmac>
  # One value per incident field, written in your product's template syntax. Each value renders to that
  # field's JSON value, quotes included. We add eventType and the keys, and build the body the customer pastes
  incident:
    incidentId: <required: renders to a string unique per alert firing>
    title: <required: renders to a string>
    priority: <required: renders to CRITICAL | HIGH | MEDIUM | LOW | MINIMAL>
    action: <optional: renders to created | updated; "created" when absent>
    timestamp: <optional: renders to the alert's start time, RFC 3339>
    description: <optional: renders to a string>
    service: <optional: renders to a string>
    data: <optional: renders to a JSON object>
docs_url: <https URL of your product documentation>
support_url: <https URL customers use to reach your support>
# Required on every new or changed connector. A company team address, such as support@ or security@,
# never one person's mailbox. AWS reaches you here about this connector, including security notices
contact_email: <email>
# 1 to 20 GitHub usernames (octocat) who may change this connector, without a leading @. The schema also
# accepts teams (org/team), but the check-partner-maintainers check never passes a team
maintainers: [<github-username>]
```

### Rules worth knowing before you write it

- **Your server must require authentication.** We send an unauthenticated MCP `initialize` to every endpoint. It must answer 401 or 403. A 200 fails, because the platform refuses servers that accept anonymous calls.
- **Regions go in `endpoints`.** If your service runs in a fixed list of regions or sites, list each one with its own URL and the label your customers already use. The customer picks from that list. Use `config` only for a name the customer owns, such as an instance or stack, or for the host and port of a server they run.
- **Templated values.** A `{{config.<name>}}` placeholder fills a whole host label or path segment of a URL, never part of one, or a whole `exchange_parameters` value. Its `pattern` is `^...$` built only from these pieces: lowercase letters, digits and `-` as literal text; the classes `[a-z0-9-]` and `[0-9]`, each with a count `{n}` or `{m,n}`; and groups of alternatives such as `(us1|us2|eu)`, with `|` only inside a group. No other class, such as `[a-z]`, no `+`, `*` or `?`, and no pattern that matches an empty value. For example `^[a-z0-9-]{1,63}$`, `^(us1|us2|eu)$` or `^stack-[0-9]{1,4}$`. A server your customers run also uses `[a-z0-9.-]` for its host (next rule).
- **Servers your customers run.** If customers can run your MCP server themselves, add an entry with two fields for its host and its port: `https://{{config.host}}:{{config.port}}/mcp`, with `pattern: "^[a-z0-9.-]{1,253}$"` for `host` and `pattern: "^[0-9]{1,5}$"` for `port`. Only the host field may allow `.`. If the same server also issues tokens, its `exchange_url`, `authorization_url` or `authorization_server` uses the same two fields, such as `https://{{config.host}}:{{config.port}}/oauth/token`, and the customer's values fill both. Use these fields only in URLs for that server: a single auth URL qualifies only when every endpoint is that server, so with vendor endpoints too, give one URL per label. A server the internet can't reach, or one on a port other than 443, is reached through a private connection, which the customer picks when they connect. Your file declares nothing for it.
- **Headers.** The catalog check rejects reserved headers such as `Host`, `Content-Type`, `Cookie`, `User-Agent` or anything starting with `x-amz-`, `x-amzn-`, `x-forwarded-`, `proxy-` or `sec-`. `Authorization` is allowed.
- **The definition is the complete list of places a customer's credentials can go.** The platform rejects a registration whose endpoint, token URL or authorization server is not in your file, apart from the host and port a customer types for a server they run.
- **Plain YAML.** `connector.yaml` must be UTF-8 YAML that every parser reads the same way. The `validate-skills` check rejects anchors (`&`), aliases (`*`), tags (`!`), `<<` keys, duplicate keys, a `[...]` or `{...}` that spans lines, and a tab outside a quoted value, block scalar or comment. It also rejects an unquoted value that some parsers read as another type, such as `yes`, `off`, `1.0`, `010` or `2026-11-08`, so quote it. `true` and `false` are fine. The full list is under "Skill Publishing Rules" in [CONTRIBUTING.md](../CONTRIBUTING.md#skill-publishing-rules).
- **`tier`.** A partner's connector declares `partner-managed`. `aws-managed` is only for a connector an AWS team builds and supports, listed in [`.github/aws-managed-connectors.json`](../.github/aws-managed-connectors.json) on `main`. The `validate-pr-checklist` check fails a changed `connector.yaml` that declares any other tier (see "Partner Connectors" in [CONTRIBUTING.md](../CONTRIBUTING.md#partner-connectors)).
- **`contact_email`.** The `validate-pr-checklist` check fails a pull request that changes a connector whose `connector.yaml` sets no `contact_email`. The schema will require it once every connector on `main` has one.
- **`maintainers`.** The `check-partner-maintainers` check reads `maintainers` on `main`, so a pull request can't add its own author. A team never passes the check, because GitHub doesn't show a company's teams to anyone outside it. Section 9 explains when a pull request needs the `partner-managed-verified` label instead.

### Choosing an auth type

The four types are the flows a custom MCP server can already use in the console. You can offer more than one, at most one of each type, and the customer picks one when connecting. An API key authenticates the agent itself, so a customer can give it its own permissions and tell its calls apart in your audit logs, while a sign-in acts as the person who signed in. Each type below is one entry of the `auth` list, and the console decides how each is shown to the customer. Your file never contains a customer's key, client ID or secret: the customer enters those in the console. Where a URL is shown as `{ <label>: <https URL> }`, give one per `endpoints` label if you run a token server per region, or a single URL otherwise.

**`api_key`**: the customer pastes one value per header.

```yaml
- type: api_key
  # 1 to 3. The console asks for each value by its label and stores it as a secret
  headers:
    # header is the HTTP header your server reads. prefix is optional fixed text sent before the value
    - { header: Authorization, label: <at most 64>, prefix: "Bearer " }
```

A header carries exactly what the customer pastes, after the prefix, so HTTP Basic (two values in one header) is not supported, and neither is a fixed header with no customer value. If your server needs either, tell us.

**`oauth_client_credentials`**: the customer enters a client ID and secret created in your product.

```yaml
- type: oauth_client_credentials
  exchange_url: <https URL> | { <label>: <https URL> }
  # Optional
  scopes: [<scope>]
  # Optional. Non-secret parameters added to the token request: a fixed value,
  # or {{config.<name>}} when the customer supplies it
  exchange_parameters:
    - { name: <string>, value: <string> }
```

**`oauth_3lo`**: the customer signs in to your product. Without `client_id`, they first enter their own client ID and secret.

```yaml
- type: oauth_3lo
  authorization_url: <https URL> | { <label>: <https URL> }
  exchange_url: <https URL> | { <label>: <https URL> }
  # Optional
  scopes: [<scope>]
  # Optional. One public client you publish for every customer
  client_id: <string>
  # Optional, default false. Your server supports a PKCE code challenge. Required true with client_id
  pkce: <boolean>
```

If you publish a `client_id`, register our callback URL for every AWS region where the connector is offered; we send you the list.

**`dynamic_client_registration`**: the customer signs in, and Ops Agent registers its own client with your authorization server, as the console's "Enable Dynamic Client Registration" option does for a custom MCP server.

```yaml
- type: dynamic_client_registration
  # Your authorization server's issuer identifier: the value in authorization_servers
  # of your server's /.well-known/oauth-protected-resource
  authorization_server: <https URL> | [<https URL>, <https URL>] | { <label>: <https URL> | [<https URL>, <https URL>] }
```

Registration fails unless discovery finds this server. That means three things: your MCP server's 401 response carries a `WWW-Authenticate` header, your protected resource metadata lists this server in `authorization_servers` (in any position), and the server's own metadata gives the same value as `issuer`. A trailing slash doesn't matter.

**Moving to a new authorization server.** While you move from an old server to a new one, `authorization_server` may list both: a list of 1 or 2 https URLs, for every endpoint or per label. Use a list only for that move. Registration accepts whichever listed server discovery finds, in any order, and the two must differ. Bump the version. Connections made through the old server must reconnect after the move. Remove the old server in a later version. Your DNS TXT record must cover each listed server's domain.

### Tools

You do not list your tools. Ops Agent discovers them from your server's `tools/list` when a customer connects, as it does for any custom MCP server, and the customer chooses which tools to enable and which need an operator's approval before they run. Your tools' MCP annotations suggest that choice to the customer, so keep them accurate. A tool you add later reaches customers the same way, with no pull request.

## 5. Logos and `README.md`

- **Logos:** `logo.svg` is required and is shown on both light and dark console themes. If it doesn't read well on a dark background, also add `logo-dark.svg`. Each is an SVG with the `viewBox` cropped to the artwork. A plain SVG export from a design tool such as Illustrator usually passes. The catalog check fails a logo over 16 KiB, and accepts only shapes, paths, gradients and clip paths, so text, embedded images, masks, filters, scripts and outside links fail. The `build-docs` check also fails on a logo with a script, an embedded image, a filter, an event handler or a link to anything outside the file.
- **README:** the steps a customer takes inside your product before connecting: where to create the API key or OAuth client, which permissions it needs, and which region or site value to pick. The console renders it as the setup guide next to the connection form. Do not repeat the Ops Agent side; the console handles that. Write it in Markdown. The `build-docs` check fails on any HTML the catalog site removes, such as `<video>`, `<iframe>`, inline styles, or a link with a scheme other than http, https or mailto.

The catalog check requires every connector file to be UTF-8 text of at most 1 MiB, and `connector.yaml` to be at most 32 KiB. The `validate-skills` check also fails a `connector.yaml` over 32 KiB or not in UTF-8.

## 6. Skills (`SKILL.md`)

A skill teaches the agent how to use your tools: which tool answers which question, your query language with examples, a typical investigation, rate limits and pitfalls. Name it in `connector.yaml` under `skills:`; after connecting, the console offers it and the customer chooses whether to install it.

```yaml
---
# Starts with your product's name, such as acme-log-search, never a generic name like log-search
name: <your-product>-<skill>
description: <1 to 1024 characters: what it does and when the agent should use it>
metadata:
  # GitHub usernames (octocat) or teams (org/team), comma-separated, without a leading @
  author: <github-username or org/team>
  version: "1.0.0"
  # One line, at most 200 characters, shown as the skill's card text
  summary: "<one line>"
  tier: partner-managed
  # The agents that load the skill, comma-separated, from .github/scripts/skill-rules/agent-types.json: GENERIC (every
  # agent, never combined), CHAT, INCIDENT_TRIAGE, INCIDENT_RCA, INCIDENT_MITIGATION, INCIDENT_UI, PREVENTION,
  # CODE_CHANGE_RISK_ANALYSIS, RELEASE_READINESS_REVIEW. RELEASE_TESTING is deprecated: an error as the only
  # value, a warning beside another. Without the key the skill loads for every agent
  aws-devops-agent-skills.agent-types: "INCIDENT_TRIAGE, INCIDENT_RCA"
---
```

The body is Markdown instructions for the agent and follows the repository's skill rules in [CONTRIBUTING.md](../CONTRIBUTING.md#skill-publishing-rules), which the `validate-skills` check applies. Metadata values are always quoted text. Skills come only from this repository; Ops Agent does not read skills from your server's MCP resources.

A partner-managed skill has no `evals/evals.json`. Instead it commits `evals/exemptions.json` with this exact content:

```json
{
  "structure":      { "reason": "Partner-managed skill: skill evaluation tool results aren't produced for partner-managed skills." },
  "best-practices": { "reason": "Partner-managed skill: skill evaluation tool results aren't produced for partner-managed skills." },
  "functional":     { "reason": "Partner-managed skill: skill evaluation tool results aren't produced for partner-managed skills." }
}
```

You attach no testing evidence to the pull request: you test your skill, and a maintainer checks that it installs and loads before the connector that recommends it is promoted.

Every change to a skill's published files needs the next version, and a published version never changes. Changes only to `evals/`, `.skilleval.yaml` or `CHANGELOG.md` need no new version. Raise `metadata.version` one step from the version on `main`, such as `1.0.0` to `1.0.1`, `1.1.0` or `2.0.0`, once per pull request: bumping again after review feedback fails the `validate-skills` check. Add a `CHANGELOG.md` entry for it. A skill change goes live once it merges and deploys, without the production step your connector needs (Section 9), and customers who installed the skill choose when to update. Changing a skill needs no new connector version. To retire one, set `deprecated: "true"` and remove it from your connector's `skills:` in the same pull request; installed copies keep working.

Open a pull request that changes your skill from a GitHub user in `maintainers` of the connector that lists it; from any other author, it waits until your APN-registered business email confirms that author by replying all to our email, and a maintainer adds the `partner-managed-verified` label. A partner-managed skill that no partner-managed connector lists always needs the label. The pull request also needs an approving review of its latest commit from an Ops Agent maintainer, a code owner of `/connectors/` in [`.github/CODEOWNERS`](../.github/CODEOWNERS), before we merge it; the `check-partner-skill-approval` check reports it. A push after the approval needs a new approval, so push every change before you ask for review.

A skill's published files are everything in its folder except `evals/`, `.skilleval.yaml` and `CHANGELOG.md` at the skill root. The published files are at most 100 files, each at most 1 MiB, and at most 4,128,768 bytes (4 MiB less a margin) once zipped, and the `SKILL.md` frontmatter is at most 32 KiB. Files other than `SKILL.md` may be binary, such as images. Each published file needs an extension that [`skills/.gitignore`](../skills/.gitignore) allows, and none may start with `#!`. Anywhere in the skill folder, `evals/` included, there can be no `scripts/` folder and no executable bit.

## 7. Alerts that open investigations (`triggers`)

If your product can send a webhook when an alert fires, `triggers` lets a customer wire it to Ops Agent so the alert opens an investigation.

- `auth: api_key` means your product sends `Authorization: Bearer <key>`. Use `hmac` only if your product can sign `timestamp:body` with HMAC-SHA256.
- `incident` holds one value per field of the Ops Agent incident payload. The fields and their names are fixed; you supply only the values.

| Field | Required | What the value must render to |
|---|---|---|
| `incidentId` | Yes | A string unique per alert firing. A second event with the same id is dropped, so do not use only the alert definition's id |
| `title` | Yes | A string: the alert name |
| `priority` | Yes | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` or `MINIMAL` |
| `action` | No | `created`, the default when you leave it out. Recovery events are ignored, so do not send them |
| `timestamp` | No | When the alert started, RFC 3339. The agent uses it as the incident start |
| `description` | No | A string: what fired and why |
| `service` | No | A string: the affected service |
| `data` | No | A JSON object with anything that helps the investigation: resource, account, region, time window, a deep link back to your product |

**How to write a value.** Each value is a fragment in your product's template syntax that renders to that field's complete JSON value, quotes included. In YAML, wrap it in single quotes:

```yaml
  incident:
    # A string built from variables: put the JSON quotes inside the fragment
    incidentId: '"{{ alert.id }}-{{ alert.fired_at }}"'
    # Your product escapes the value and adds the quotes itself
    title: '{{ alert.name | json_escape }}'
    # A fixed value
    priority: '"HIGH"'
```

Prefer your product's JSON-escaping filter for free text such as names and descriptions, so a quote or a line break in an alert name cannot break the body. Inside YAML single quotes, write a literal `'` twice: `default(value='')` becomes `default(value='''')`.

**What the customer sees.** After connecting, the console shows the customer the webhook URL, the header, and the full body we build from your values, `{ "eventType": "incident", "incidentId": ..., "title": ..., ... }`, ready to paste into your product. Your README tells them where.

**What we check.** We replace your variables with sample values. A variable is anything written `{{...}}`, `{%...%}`, `${...}`, `$WORD` or `<<...>>`; if your product writes variables another way, tell us. Inside JSON quotes a variable becomes a bare word, and outside them a quoted string. We require each value to be valid JSON of the right type, with literal `priority` and `action` values from the lists above and a variable in `incidentId`. Then we check the full body against the payload. A payload that does not match is accepted by the webhook but opens no investigation, so this check is what catches a mistake before your customers do.

## 8. Updating your connector later

Every change to your connector's files needs a higher `version`:

- **MAJOR**: existing customers would have to reconnect. That covers removing or changing an `auth` option, a change to an endpoint URL or domain, a new `config` field, or a removed endpoint.
- **MINOR**: additions that do not break anyone, such as a new `auth` option, a new endpoint, a skill, or a template change. Tools are not part of your definition, so adding or changing one needs no new version, but a material change to a tool needs notice first (Section 2).
- **PATCH**: display text, or a change to `maintainers`.

A published version is never changed or removed. To retire a connector, set `deprecated: true` and, if one exists, `replacement: <other-name>`, at a higher version: the console stops offering it to new customers, and existing connections keep working. You can reverse it later by removing both fields, again at a higher version.

## 9. From pull request to production

1. **Test first with today's custom MCP registration.** Make sure your server works with Ops Agent as a custom MCP server before you write the definition. It is the same registration path the connector uses.
2. **Register in APN and publish a DNS TXT record.** Your company must be registered in the [AWS Partner Network](https://docs.aws.amazon.com/partner-central/latest/getting-started/registration-form.html) (APN), with a business email and an assigned AWS contact, such as a Partner Development Manager. To show that you control your connector's domains, publish this TXT record on each registrable domain of your endpoints, `exchange_url`, `authorization_url` and `authorization_server`:

   ```text
   _aws-ops-agent.<domain>.  3600  IN  TXT  "connectors=<your-name>"
   ```

   The registrable domain follows the [Public Suffix List](https://publicsuffix.org/): `mcp.us.acme-observability.example` and `{{config.instance}}.acme-observability.example` both give `acme-observability.example`. `connectors=` names your connector; when several share the domain, separate them with commas. When `contact_email` is on a different domain, add that domain inside the quotes, such as `"connectors=acme-observability contact=acme-corp.example"`. If customers type the host of a server they run, publish the record on the domain of `docs_url` instead. Check it with `dig +short TXT _aws-ops-agent.<domain>`, which prints the quoted value. Keep the record as long as your connector is listed. A maintainer checks it on every pull request for your connector and once a year, and we don't merge a pull request while it is missing; no check in this repository reads it. If your connector was listed before December 1, 2026, a missing record doesn't block your pull requests until your yearly confirmation.
3. **Open the PR**, with the connector, the logos, the README and the skill together. Then email the AWS account ID you will test from (Step 6) to aws-ops-agent-partner-connectors@amazon.com, naming your pull request. Don't put it in the public pull request. Put a team address, such as `support@` or `security@`, in `contact_email` (Section 4); we use it to reach you about the connector, including security notices.
4. **Confirm your company.** An Ops Agent maintainer emails your APN-registered business email, with aws-ops-agent-partner-connectors@amazon.com in Cc. The email names the pull request, its author, the GitHub users in `maintainers` and your `contact_email`. Reply all from that address to confirm, or tell us what to change. Also ask your AWS contact, such as your Partner Development Manager or Solutions Architect, to email aws-ops-agent-partner-connectors@amazon.com to confirm your AWS partnership and that the pull request's author submits it for your company. If either email hasn't arrived within four weeks, we close the pull request; reopen it once they have. We approve new partners in a review every two weeks, based on customer demand for the connector, what it adds to Ops Agent, and your AWS relationship. Once you are approved, a code owner of `/connectors/` in [`.github/CODEOWNERS`](../.github/CODEOWNERS) adds the `partner-managed-verified` label, and the `check-partner-maintainers` check passes. The label counts only when added after your last push, so push every change before then. A draft pull request passes the check until it is marked ready for review.
5. **Review.** An Ops Agent maintainer runs the catalog check, reviews the files, and merges. Once it merges, the public catalog site lists your connector with a **Coming Soon** label.
6. **You test in production.** Our pre-production stage is not open to partners, so we allowlist your AWS account for your connector in production. Only that account sees the connector, under **Add a capability**. Connect it with your own credentials, make a few tool calls in an investigation, fire one alert if you declared `triggers`, and tell us the result. A merged change reaches each AWS region as our deployment rolls out, over several days.
7. **Launch.** A maintainer opens one pull request that promotes the version you tested, in [`releases.yaml`](releases.yaml). The public catalog site removes the Coming Soon label once it merges, and the console in each AWS region offers it to every customer as our deployment reaches that region over the following days. We then remove your account from the allowlist.

Your later updates follow the same path; testing a later version in production yourself is optional. A later pull request passes `check-partner-maintainers` when its author is a user in `maintainers` on `main` and it leaves `maintainers` unchanged. A change to `maintainers`, or a pull request from anyone else, needs the same email confirmation: we email your APN-registered business email naming the new users, you reply all, and a code owner of `/connectors/` then adds the `partner-managed-verified` label.

Once a year, and when your company is acquired or changes owners, we email your APN-registered business email and `contact_email`. Reply from your APN-registered email within 30 days to confirm the GitHub users who may change your connectors and your `contact_email`, and keep your DNS TXT record in place. If either has changed, also open a pull request that updates `maintainers`. With no reply, or no record, after 30 days, we remove the connector.

---

## Appendix: Worked example

A made-up company, Acme Observability, with an MCP server in two regions. Its customers can connect with an API key or by signing in.

```
connectors/acme-observability/
├── connector.yaml
├── logo.svg
├── logo-dark.svg
└── README.md
skills/acme-observability-investigation/
├── SKILL.md
└── evals/
    └── exemptions.json
```

```yaml
schema_version: 1
name: acme-observability
version: 1.0.0
title: Acme Observability
vendor: Acme Observability, Inc.
description: Query Acme logs, metrics and traces during investigations.
categories: [telemetry]
tier: partner-managed
type: mcp
mcp:
  # One entry per Acme region, in the labels Acme's customers already use
  endpoints:
    - { label: US, endpoint: "https://mcp.us.acme-observability.example/mcp" }
    - { label: EU, endpoint: "https://mcp.eu.acme-observability.example/mcp" }
  auth:
    # The default: a read-only API key the customer creates for the agent
    - type: api_key
      headers:
        - { header: Authorization, label: Acme API key, prefix: "Bearer " }
    # Or sign in as a person. Acme runs one authorization server per region
    - type: dynamic_client_registration
      authorization_server:
        US: https://auth.us.acme-observability.example
        EU: https://auth.eu.acme-observability.example
skills: [acme-observability-investigation]
triggers:
  # Acme's alert webhooks cannot compute an HMAC signature, so the customer pastes an API key
  auth: api_key
  # The id combines the alert and its firing time, so each firing opens its own investigation
  incident:
    incidentId: '"{{ alert.id }}-{{ alert.fired_at }}"'
    title: '{{ alert.name | json_escape }}'
    priority: '"HIGH"'
    timestamp: '"{{ alert.fired_at }}"'
    description: '{{ alert.description | json_escape }}'
    data: '{ "link": "{{ alert.url }}" }'
docs_url: https://docs.acme-observability.example/ops-agent
support_url: https://support.acme-observability.example
contact_email: ops-agent@acme-observability.example
maintainers: [acme-jdoe, acme-asmith]
```

What the example shows:

- **Regions.** Each region has its own MCP URL, so the customer picks US or EU when connecting, and the per-region `authorization_server` follows that choice.
- **Two auth options.** The API key comes first, so it is the default; signing in is the alternative for customers who want the agent to act as a person.
- **Logos.** `logo-dark.svg` is there because Acme's logo is dark text that would disappear on the dark theme.
- **Triggers.** `title` and `description` use Acme's JSON-escaping filter, which adds the quotes itself; `incidentId` and `timestamp` put the quotes in the fragment.
- **Maintainers.** Two named GitHub users, one of whom opens the pull request.
- **DNS TXT record.** Every endpoint, every authorization server and `contact_email` are on `acme-observability.example`, so Acme publishes one record with no `contact=` part: `_aws-ops-agent.acme-observability.example.  3600  IN  TXT  "connectors=acme-observability"`.
