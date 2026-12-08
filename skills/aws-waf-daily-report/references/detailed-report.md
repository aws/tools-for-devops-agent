# Detailed report format

Audience: security engineering / SOC / platform.

## Required sections

1. Window — start/end UTC and generation time
2. Inventory — each Web ACL with ARN, scope, region, default action, associations, capacity
3. Rule map — managed versus custom rules, priorities, actions/overrides, metric names
4. 24-hour metrics — per Web ACL totals and notable hourly spikes
5. Recent samples — only from the last three hours or less
6. Logging — enabled or not, destinations, `aws-waf-logs-*` presence
7. Prerequisite / IAM findings — denied calls and setup gaps
8. Tuning recommendations — false-positive suspects, count-mode candidates, missing managed groups
9. Appendix — errors and excluded scopes/regions

## Style

- Prefer tables for inventory and metrics
- Separate confirmed facts from hypotheses
