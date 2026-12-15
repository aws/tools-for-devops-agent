# Own-CloudFront Check

Use this at Step 3 when a large NAT Gateway destination is in the `CLOUDFRONT` range of `ip-ranges.amazonaws.com`. Workloads in the VPC may be calling a CloudFront distribution that the account itself owns. That traffic goes out through the NAT Gateway to a CloudFront edge, and often back to an origin in the same account.

Don't label CloudFront traffic as third-party CDN traffic until you've run this check.

## Step 1 — Check the account's Anycast static IP lists

```
aws cloudfront list-anycast-ip-lists
aws cloudfront get-anycast-ip-list --id <anycast-ip-list-id>
```

Anycast static IPs are dedicated to the account that requested them ([Request Anycast static IPs](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/request-static-ips.html)). If a destination is in one of these lists, find the distributions that use the list:

```
aws cloudfront list-distributions-by-anycast-ip-list-id --anycast-ip-list-id <anycast-ip-list-id>
```

Label the finding **Verified**.

## Step 2 — Otherwise, compare with the distributions' DNS names

Most distributions serve from shared CloudFront IP addresses, which also serve other customers. An IP address alone can't show that the traffic is the account's own.

1. List the account's distributions and their names:
   ```
   aws cloudfront list-distributions
   ```
   Record each distribution's `DomainName` and `Aliases`.
2. The agent has no shell, so give the customer a lookup to run from an instance behind the NAT Gateway, during the analysis window:
   ```
   dig +short <alias-or-cloudfront-domain> A
   dig +short <alias-or-cloudfront-domain> AAAA
   ```
   Resolve from inside the VPC: CloudFront answers with nearby edge addresses, and they change over time.
3. If the returned addresses match the large NAT Gateway destinations, label the finding **Assumption**: workloads are likely reaching the account's own distribution. State that the match is by DNS, not proof.

## Step 3 — Report it and give the options

Report it as workloads reaching their own CDN through the NAT Gateway, in GB and percent. Then compare the options:

| Option | NAT Gateway processing | Tradeoffs |
|---|---|---|
| Call the origin over a private path (for example an internal load balancer or private DNS name for the origin) | Removed for that traffic | Gives up CloudFront caching for these callers, so the origin takes their load; needs a private route to the origin |
| Read an S3 origin directly through the S3 Gateway Endpoint | Removed for that traffic, same Region only (Hard Rule 1) | Gives up caching; the bucket policy may allow only CloudFront and would need to allow the endpoint path |
| IPv6 through an egress-only internet gateway | Removed for the IPv6 share of that traffic | Needs dual-stack subnets, a route to the egress-only internet gateway, IPv6 enabled on the distribution, and clients that use IPv6. CloudFront still charges its data transfer for these requests. Java prefers IPv4 unless `java.net.preferIPv6Addresses=true` is set ([Java networking properties](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/doc-files/net-properties.html)) |

An egress-only internet gateway has no charge of its own; EC2 data transfer charges still apply ([egress-only internet gateway](https://docs.aws.amazon.com/vpc/latest/userguide/egress-only-internet-gateway.html)). Don't quote prices.

Flow logs can't show which requests were cache hits, so this skill can't say how much load a private path would add to the origin. Say so in the limitations block.
