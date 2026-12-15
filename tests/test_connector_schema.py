"""Tests for the string and URL rules in connectors/schema/v1/.

Standard library only, so the repository's test job runs them without a JSON Schema
dependency. A small evaluator covers the keywords these rules use; the schemas
as a whole are validated by the connector check that consumes them.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "connectors" / "schema" / "v1"
CONNECTOR = json.loads((SCHEMA_DIR / "connector.schema.json").read_text(encoding="utf-8"))

# RE2, used by Go, Rust and some server SDKs, has no lookaround or backreferences.
RE2_UNSUPPORTED = re.compile(r"\(\?<?[=!]|\\[1-9]")


def patterns(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "pattern" and isinstance(value, str):
                yield value
            else:
                yield from patterns(value)
    elif isinstance(node, list):
        for item in node:
            yield from patterns(item)


def resolve(schema: dict) -> dict:
    ref = schema.get("$ref")
    if ref is None:
        return schema
    node = CONNECTOR
    for part in ref.removeprefix("#/").split("/"):
        node = node[part]
    return resolve({**node, **{k: v for k, v in schema.items() if k != "$ref"}})


TYPES = {"string": str, "array": list, "object": dict}


def accepts(schema: dict, value) -> bool:
    """Whether ``value`` satisfies a schema built from the keywords below.

    As in JSON Schema, string, array and object keywords apply only to values of that type.
    """
    schema = resolve(schema)
    if "type" in schema and not isinstance(value, TYPES[schema["type"]]):
        return False
    checks = [
        "const" not in schema or value == schema["const"],
        all(accepts(s, value) for s in schema.get("allOf", [])),
        "anyOf" not in schema or any(accepts(s, value) for s in schema["anyOf"]),
        "oneOf" not in schema or sum(accepts(s, value) for s in schema["oneOf"]) == 1,
        "not" not in schema or not accepts(schema["not"], value),
    ]
    if isinstance(value, str):
        checks += [
            "minLength" not in schema or len(value) >= schema["minLength"],
            "maxLength" not in schema or len(value) <= schema["maxLength"],
            "pattern" not in schema or re.search(schema["pattern"], value) is not None,
        ]
    if isinstance(value, list):
        checks += [
            "minItems" not in schema or len(value) >= schema["minItems"],
            "maxItems" not in schema or len(value) <= schema["maxItems"],
            not schema.get("uniqueItems") or len({json.dumps(v, sort_keys=True) for v in value}) == len(value),
            "items" not in schema or all(accepts(schema["items"], v) for v in value),
        ]
    if isinstance(value, dict):
        checks += [
            "minProperties" not in schema or len(value) >= schema["minProperties"],
            "propertyNames" not in schema or all(accepts(schema["propertyNames"], k) for k in value),
            # shortcut: no "properties" support; add it before testing a schema that has both.
            "additionalProperties" not in schema or all(accepts(schema["additionalProperties"], v) for v in value.values()),
        ]
    return all(checks)


DEFS = CONNECTOR["$defs"]
PREFIX = DEFS["apiKeyAuth"]["properties"]["headers"]["items"]["properties"]["prefix"]
CONFIG_PATTERN = DEFS["mcp"]["properties"]["config"]["items"]["properties"]["pattern"]
AUTHORIZATION_SERVER = DEFS["dynamicClientRegistrationAuth"]["properties"]["authorization_server"]
OLD, NEW = "https://auth.acme.example/oauth", "https://login.acme.example"


class SchemaFilesTests(unittest.TestCase):
    def test_every_schema_file_is_json(self):
        for path in sorted(SCHEMA_DIR.glob("*.json")):
            with self.subTest(path.name):
                json.loads(path.read_text(encoding="utf-8"))

    def test_every_pattern_compiles_and_avoids_what_re2_lacks(self):
        for path in sorted(SCHEMA_DIR.glob("*.json")):
            for pattern in patterns(json.loads(path.read_text(encoding="utf-8"))):
                with self.subTest(file=path.name, pattern=pattern):
                    re.compile(pattern)
                    self.assertIsNone(RE2_UNSUPPORTED.search(pattern))


class StringRuleTests(unittest.TestCase):
    def check(self, schema: dict, good: list[str], bad: list[str]) -> None:
        for value in good:
            with self.subTest(accepts=value):
                self.assertTrue(accepts(schema, value))
        for value in bad:
            with self.subTest(rejects=value):
                self.assertFalse(accepts(schema, value))

    def test_maintainers_are_usernames_or_teams_without_an_at_sign(self):
        self.check(
            {"$ref": "#/$defs/githubHandle"},
            good=["octocat", "a", "mona-lisa", "a" * 39, "acme/team-ai", "acme/team_ai", "a" * 39 + "/t"],
            bad=[
                "@octocat", "@acme/team-ai", "a" * 40, "a" * 40 + "/t", "/team", "acme/", "acme/team/sub",
                "acme/team ai", "-acme", "acme-", "mona--lisa", "acme/" + "t" * 101,
            ],
        )

    def test_a_connector_lists_1_to_20_maintainers(self):
        maintainers = CONNECTOR["properties"]["maintainers"]
        self.assertEqual((maintainers["minItems"], maintainers["maxItems"]), (1, 20))

    def test_a_contact_email_is_one_address(self):
        self.check(
            CONNECTOR["properties"]["contact_email"],
            good=["devops-agent@acme.example", "a@b.co", "partner.alerts+aws@acme.example"],
            bad=["acme", "a@b", "a b@acme.example", "@acme.example", "a@@acme.example", "a@acme.example ", "x" * 250 + "@a.co"],
        )

    def test_categories_include_devops(self):
        categories = CONNECTOR["properties"]["categories"]["items"]["enum"]
        self.assertEqual(categories, ["cloud", "telemetry", "pipeline", "communication", "devops", "security"])

    def test_a_header_prefix_takes_no_placeholder(self):
        self.check(PREFIX, good=["Bearer ", "Token ", "", "{x}", "a{"], bad=["{{config.x}}", "Bearer {{config.x}}", "{{"])

    def test_a_config_pattern_is_anchored(self):
        self.check(CONFIG_PATTERN, good=["^(us1|us2|eu)$", "^[a-z0-9-]{1,63}$"], bad=["[a-z0-9-]+", "^[a-z]+", "[a-z]+$"])

    def test_versions_are_strict_semver_with_short_parts(self):
        self.check(
            {"$ref": "#/$defs/version"},
            good=["0.0.0", "1.4.0", "1234567890.0.1"],
            bad=["1.0", "01.0.0", "1.0.0-beta", "12345678901.0.0", "v1.0.0"],
        )

    def test_a_dcr_authorization_server_is_one_or_two_https_urls_per_label(self):
        self.check(
            AUTHORIZATION_SERVER,
            good=[
                OLD,
                [NEW],
                [OLD, NEW],
                {"US": [OLD, NEW], "EU": ["https://auth.eu.acme.example", "https://login.eu.acme.example"]},
                {"US": [OLD, NEW], "EU": "https://auth.eu.acme.example"},
                {"US": OLD},
            ],
            bad=[
                [OLD, NEW, "https://third.acme.example"],
                [OLD, OLD],
                [],
                "http://auth.acme.example",
                [OLD, "http://login.acme.example"],
                {"US": ["http://auth.acme.example"]},
                {"US": [OLD, NEW, "https://third.acme.example"]},
                {"US": [OLD, OLD]},
                {"US": []},
                {},
                {"": OLD},
                [[OLD]],
            ],
        )

    def test_a_list_is_only_for_authorization_server(self):
        for auth, field in [("oauth3loAuth", "exchange_url"), ("oauth3loAuth", "authorization_url"),
                            ("oauthClientCredentialsAuth", "exchange_url")]:
            schema = DEFS[auth]["properties"][field]
            with self.subTest(auth=auth, field=field):
                self.assertEqual(schema, {"$ref": "#/$defs/urlOrLabelMap"})
                self.assertTrue(accepts(schema, OLD))
                self.assertTrue(accepts(schema, {"US": OLD}))
                self.assertFalse(accepts(schema, [OLD]))
                self.assertFalse(accepts(schema, [OLD, NEW]))
                self.assertFalse(accepts(schema, {"US": [OLD, NEW]}))

    def test_names_are_slugs(self):
        self.check(
            {"$ref": "#/$defs/capabilityName"},
            good=["sumologic", "acme-observability", "a"],
            bad=["Sumo", "sumo_logic", "-acme", "acme-", "a--b", "a" * 65],
        )


if __name__ == "__main__":
    unittest.main()
