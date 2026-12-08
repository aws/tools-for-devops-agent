# WAFv2 reporting prerequisites

## Product

- Confirm the account uses AWS WAFv2, not classic WAF.
- Confirm at least one Web ACL exists for `CLOUDFRONT` and/or `REGIONAL`.

## Scope and region

| Scope | Region rule |
| --- | --- |
| `CLOUDFRONT` | Create and call APIs in `us-east-1` |
| `REGIONAL` | Web ACL and protected resource share one region |

## Observability

1. Enable CloudWatch metrics on each Web ACL and important rules.
2. Enable sampled requests when operators need recent examples.
3. For full-day request forensics, enable WAF logging to a CloudWatch log group named `aws-waf-logs-*` (or another supported destination).
4. Expect no metrics/samples from an ALB tied to an empty Web ACL.

## Auth model

Use the Ops Agent / DevOps Agent host identity. Do not request static access keys from the user.
