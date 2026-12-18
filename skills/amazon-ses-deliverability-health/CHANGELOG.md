# Changelog

All notable changes to the `amazon-ses-deliverability-health` skill are documented here.

## 1.0.0

- Initial release for the Incident RCA and Chat agent types.
- Decision tree that maps SES API v1 and v2 errors and SMTP replies (sending paused, MAIL
  FROM not verified, unverified address, quota and rate, not found, access denied) to the
  layer that causes them.
- Account gate that treats `SHUTDOWN` as an AWS pause and `PROBATION` as a review that
  still allows sending.
- Checks along the full sending path: configuration set sending state (an identity's
  default, sets named per send, and every set in the account), identity precedence,
  sending authorization, tenants, custom MAIL FROM status including `FAILED`, DKIM (Easy
  DKIM and BYODKIM), SPF at the MAIL FROM domain, DMARC alignment and
  organizational-domain fallback, suppression settings, delivery options, dedicated IP
  warm-up, quota and rate, and the sandbox.
- Reputation and tracking: reputation metrics as fractions, reputation alarms, event
  destinations, feedback forwarding and identity SNS topics, Virtual Deliverability
  Manager, and the Deliverability dashboard.
- Sending-path sweep with API pacing and caps, so an investigation reports every other
  blocker under its own symptom.
- Data-handling rules: recipients reported by domain only, no message content, no Lambda
  code or environment variables, and every remediation given as a manual operator step.
- Investigation, readiness-review, and "why isn't mail arriving" report shapes, and a
  reference file with error mappings, field values, thresholds, DNS records, CloudTrail
  event names, and remediation commands.
- Review changes before merge: addressed the SES SME review on the pull request
  (enforcement states, DKIM records per Region and BYODKIM, MAIL FROM `FAILED`, sweep
  paging and limits, separate-blocker symptoms, data handling, and the evals).
