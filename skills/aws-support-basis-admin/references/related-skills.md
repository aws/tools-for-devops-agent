# Related skills: hand-offs and fallbacks

This skill works on its own. A related skill is optional: when the evidence points to its layer and a skill for that layer is available, load it (one at a time). Otherwise run the short fallback below and say that part was not assessed.

| Question | Skill or owner | When to hand off | Fallback if it is not available |
|---|---|---|---|
| HANA memory, SQL, backups, replication state | `aws-support-hana-dba` | The application is up but slow and the database is suspected, or a database script was refused | Run `abap_probe` and the SQL guard only, say HANA internals were not assessed, and name the DBA |
| Takeover, cluster actions, failover readiness, a go/no-go | the failover and cluster owner | The user asks "can we fail over", or the cluster must be diagnosed | Report the read-only cluster snapshot from `cluster-read-only.md` and the replication role from `hdbnsutil -sr_state`, then say "failover readiness: not assessed" and name the cluster owner |
| Transport texts, routes, import history over time, kernel and parameter drift | a change-history review | A transport or parameter history question goes beyond the current state | Report the current state from `check_transport_status` and `check_sap_profile_parameters`, and say the history was not assessed |
| Users, authorizations, security audit | the security owner | The question is about access, not operations | Say it is out of scope here and name the security owner. Never read user master tables |
| AWS cost, EC2, EBS, CloudWatch, CloudTrail | AWS tools or the cost specialist | The question is about the AWS side | Send no SSM command; for a CloudTrail lookup use a helper that has the change-investigation skill |
