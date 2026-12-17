# Target selection and multi-hop paths (all engines)

Load this after classifying a database's support status (SKILL.md Phase 1 Step 4),
for every non-SUPPORTED database and for any database the user asks about a target
for. Read-only.

**Target selection (all engines, one rule).** Recommend the HIGHEST valid major target
and always name an alternative. Open-source engines: use `ValidUpgradeTarget` and the
alternative rule in [the open-source lifecycle source](references/open-source-lifecycle-source.md).
If the vendor LTS designation cannot be confirmed from a page you can read, say it is
unverified and use the lower valid major with the latest standard-support end date as
the alternative. Oracle, SQL Server and Db2: take the highest valid major that the
engine's calendar file and edition/licensing constraints allow, and give the
calendar's curated recommendation as the alternative when it differs. Show each
major's support-end date and say which source it came from.

**Multi-hop paths and stepping stones.** If the recommended target major is itself
not SUPPORTED (EXTENDED_SUPPORT or UPCOMING_EOL), classify the target with the same
rules, then say so explicitly: name the target's own standard and Extended Support
end dates, state that the first hop is a stepping stone that stays on paid Extended
Support (MySQL/PostgreSQL) or on a forced-upgrade clock (other engines), and show
the onward hop from the target's own `ValidUpgradeTarget`. Example: MySQL 5.7 only
offers 8.0 as a major target and 8.0 is in Extended Support, so report
"5.7 -> 8.0 (stepping stone, itself in Extended Support until <date>) -> 8.4" and
advise scheduling the second hop soon. Never present a stepping stone as the final
destination.
