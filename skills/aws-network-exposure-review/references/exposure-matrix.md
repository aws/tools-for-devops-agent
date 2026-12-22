# Port exposure matrix

Use when a rule allows `0.0.0.0/0` or `::/0`.

| Port or protocol | Service | Severity when open to the internet |
|---|---|---|
| All ports, protocol `-1` | Any | Critical |
| 22 | SSH | High |
| 3389 | RDP | High |
| 23 | Telnet | High |
| 445, 135-139 | SMB and NetBIOS | Critical |
| 3306 | MySQL and MariaDB | High |
| 5432 | PostgreSQL | High |
| 1433 | SQL Server | High |
| 1521 | Oracle | High |
| 27017 | MongoDB | High |
| 6379 | Redis | High |
| 11211 | Memcached | High |
| 9200, 9300 | Elasticsearch and OpenSearch | High |
| 2375 | Docker API without TLS | Critical |
| 5900 | VNC | High |
| 80, 443 | HTTP and HTTPS | Informational on internet-facing web tiers, otherwise Medium |
| Other | Application port | Medium, and ask what the service is |

## Adjustments

- Raise one level if the resource holds a privileged instance role or sits in a subnet with other sensitive systems
- Lower one level if the resource is confirmed not reachable
- Port ranges that include a sensitive port are rated as that port
- A source of `::/0` is rated the same as `0.0.0.0/0`

## Recommendations by pattern

| Pattern | Recommendation |
|---|---|
| Administration port open to the world | Restrict to specific source ranges, or use Session Manager or a bastion and remove the rule |
| Database port open to the world | Move to a private subnet, disable public accessibility, and allow only application security groups |
| All ports open | Replace with the exact ports and sources the workload needs |
| Group referencing a broad group | Narrow the referenced group or use a dedicated group |
| IMDSv1 allowed | Require tokens for the metadata service, after checking that applications use IMDSv2 |
