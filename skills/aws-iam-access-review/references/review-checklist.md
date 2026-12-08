# IAM review checklist and thresholds

## Defaults

| Setting | Default | Notes |
|---|---|---|
| Key rotation threshold | 90 days | Use the user's value if they give one |
| Inactivity threshold | 90 days | For passwords and keys |
| Last-used evidence window | Whatever the API reports | State the window with each unused candidate |

## Password policy checks

Minimum length of at least 14, require multiple character classes where policy requires it, reuse prevention, and maximum age if the organization uses one. Report which settings are absent. Do not recommend a specific value as mandatory. Cite the organization's standard when the user provides one.

## Order of work for large accounts

1. Root and account settings
2. Credential report
3. Policies attached to the most principals, and policies with administrator or wildcard actions
4. Role trust for roles with broad permissions
5. Access Analyzer findings
6. Unused access candidates

## Severity scale

| Severity | Meaning |
|---|---|
| Critical | Account takeover is possible without further steps, for example a root access key or an open trust on an administrator role |
| High | A single compromised or abused principal can reach most of the account |
| Medium | Hygiene gap that raises risk but needs another weakness to be exploited |
| Low | Governance and cleanliness findings |
| Informational | Expected configuration worth listing |

## Recommendation style

- Prefer roles and groups over user-attached policies
- Prefer a short list of named actions and resources over wildcards
- Recommend conditions such as MFA, source constraints, or external IDs where they fit
- Present policy changes as an outline of the intended statements and mark them as needing human approval
- Never present a recommendation as already applied
