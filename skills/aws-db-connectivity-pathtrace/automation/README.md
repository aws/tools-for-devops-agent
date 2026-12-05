# IAM policy template

Least-privilege, read-only IAM policy for the `aws-db-connectivity-pathtrace` skill.
Attach it to the identity (role) the AWS Ops Agent (formerly AWS DevOps Agent)
uses when running this skill.

## What it grants
- `sts:GetCallerIdentity` to resolve the caller and account(s).
- Database describes: `rds:DescribeDBInstances`, `rds:DescribeDBClusters`. These cover RDS, Aurora, and Amazon DocumentDB, because DocumentDB describe calls authorize under the `rds:` IAM namespace.
- RDS Proxy, certificate, and event reads: `rds:DescribeDBProxies`, `rds:DescribeDBProxyTargets`, `rds:DescribeDBProxyEndpoints`, `rds:DescribeCertificates`, `rds:DescribeEvents`.
- Parameter group reads: `rds:DescribeDBParameters`, `rds:DescribeDBClusterParameters`, for the `max_connections` setting in the instance's parameter group (a number when the customer set one, the engine's default formula when it is left at the default). They are Step 2 connection posture reads for the connection-limit check at hop (a2).
- Lambda client network identity: `lambda:ListFunctions`, `lambda:GetFunctionConfiguration` (a Lambda client's subnets and security groups).
- EC2 network-path reads: instances, network interfaces, security groups and rules, network ACLs, route tables, subnets, VPCs and VPC attributes, internet gateways, VPC endpoints, prefix lists (`DescribePrefixLists` for the `cidrSet` a network ACL rule needs, and `DescribeManagedPrefixLists` for the prefix-list id and metadata a security-group rule references), peering connections, transit gateway attachments, and the VPC Reachability Analyzer read APIs (`DescribeNetworkInsightsPaths`, `DescribeNetworkInsightsAnalyses`).
- Route 53 DNS reads: `ListHostedZones`, `ListResourceRecordSets`, `GetHostedZone`.
- CloudWatch metric reads: `cloudwatch:GetMetricData`, `cloudwatch:GetMetricStatistics`, for `DatabaseConnections` and the other `AWS/RDS` metrics the skill names. Both are granted because the agent can make the same read with either call.

## Scope and safety
- Read-only. Only Describe, Get, and List actions. No write, and it does not create or start a Reachability Analyzer analysis (that is a write); it only reads an existing one.
- No log, traffic, or database data: the policy grants no CloudWatch Logs or flow-log reads and nothing that connects to a database. Its CloudWatch actions return metric statistics only. Flow-log and packet-capture analysis is handed off to the `network-log-analyzer` skill, and the live TLS handshake test is a separate, out-of-scope data-plane extension.
- `Resource` is `*`. Most of these actions accept no resource ARN, so `*` is the only option for them. The RDS instance, cluster, and proxy describes, the two parameter group reads, `lambda:GetFunctionConfiguration`, `ec2:DescribeVpcAttribute`, the two Route 53 hosted-zone reads, and `cloudwatch:GetMetricData` do accept one; they stay at `*` because the skill discovers those resources at run time.

## Use
Review, then attach as a managed or inline policy. The skill traces the path and recommends a fix; it never applies a change.
