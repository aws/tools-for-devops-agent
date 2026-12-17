# Related skills: hand-offs and fallbacks

This skill works on its own. A related skill is optional: when the evidence points to its layer and a skill for that layer is available, load it (one at a time). Otherwise run the short fallback below and say that part was not assessed.

| Question | Skill or owner | When to hand off | Fallback if it is not available |
|---|---|---|---|
| Takeover, cluster actions, failover readiness, a go/no-go | the failover and cluster owner | The user asks "can we fail over" or the cluster must be diagnosed | Report the live replication state from `check_hana_replication_status` and the read-only cluster snapshot from `cluster-read-only.md`, then say "failover readiness: not assessed" and name the cluster owner |
| Work processes, queues, ABAP dumps, the system log, jobs, interfaces, transports | `aws-support-basis-admin` | The symptom is in the application layer, or HANA is healthy and the user still sees slowness | Run `check_hana_status` and one SQL connection test only, say the application layer was not assessed and name SAP Basis |
| SAP Note references for a drifted parameter, change history over time | a change-history review | A parameter drift needs the SAP Note behind it | Report the parameter, layer, old and new value and the time; say the note lookup was not done |
| Users, authorizations, security audit | the security owner | The question is about access, not performance | Say it is out of scope here and name the security owner |
| AWS cost, EC2, EBS, CloudWatch, CloudTrail | AWS tools or the cost specialist | The question is about the AWS side | Send no SSM command; for a CloudTrail lookup use a helper that has the change-investigation skill |
