# Workload Discovery

## Goal

Turn a loose grouping signal (a tag pair, a stack, or a list of ARNs) into a
confirmed inventory of the resources that make up one workload, so IDR
onboarding covers the right things.

## Discovery methods (in preference order)

| Method | AWS API | When to use |
|--------|---------|-------------|
| Tags | `tag:GetResources` | Preferred. Resources share `Application` + `Environment` (or equivalent) tags. |
| CloudFormation | `cloudformation:ListStackResources` | Workload is a stack (or set of stacks). |
| Config | `config:ListDiscoveredResources` | Broad account inventory when tagging is inconsistent. |
| Explicit ARNs | (none) | Operator supplies the ARNs directly. |

All discovery calls are **read-only**. Never create, modify, or delete a
resource during discovery.

## Steps

1. Ask the operator for the grouping signal. Prefer a tag pair such as
   `Application=<name>, Environment=Production`.
2. Enumerate resources:
   ```
   tag:GetResources
     TagFilters: [{ Key: "Application", Values: ["<name>"] },
                  { Key: "Environment", Values: ["Production"] }]
   ```
3. Group the returned ARNs by AWS service (EC2, RDS, EKS, Lambda, ELB/ALB,
   OpenSearch, DynamoDB, etc.).
4. Present the inventory as a table and ask the operator to confirm, add, or
   remove entries. Tagging is rarely perfect — expect corrections.

## Output

```json
{
  "workload_name": "<name>",
  "regions": ["<region>"],
  "discovery_method": "tags | cloudformation | config | arns",
  "resources": [
    { "service": "AWS/RDS", "arn": "<arn>", "identifier": "<db-id>" },
    { "service": "AWS/ApplicationELB", "arn": "<arn>", "identifier": "<lb-name>" }
  ],
  "resource_count_by_service": { "AWS/RDS": 1, "AWS/ApplicationELB": 1 }
}
```

## Gate

Proceed once the operator has confirmed the inventory. If the request already
gave the grouping signal and resources were found, continue with the inventory
marked "to confirm" and ask the operator to confirm it at the end of the plan.
Stop and ask only when there is no grouping signal or nothing was found. The inventory's ARNs feed both the coverage review (Phase 2) and the
`awsidr` discovery config (Phase 4).
