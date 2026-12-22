# CloudTrail lookup recipes

## Choosing the attribute

| Question | Attribute | Notes |
|---|---|---|
| What did user X do | `Username` | For IAM users and for role session names |
| What did this key do | `AccessKeyId` | Works for long-term keys and temporary session keys |
| What happened to this resource | `ResourceName` | Name or ID as recorded, such as a bucket name or instance ID |
| Who called this API | `EventName` | Then filter results by time and principal |
| What did this service log | `EventSource` | For example `iam.amazonaws.com` |
| Only changes | `ReadOnly` set to false | Then filter further yourself |

## Regions

- IAM and global STS activity is in `us-east-1`
- Console sign-in events appear in the region of the sign-in endpoint, commonly `us-east-1`
- For everything else, query each region where the resource or principal could have acted, and list the regions you checked

## Paging and throttling

- Results come in pages. Continue until the token is empty or the window is covered
- Pace to about two requests per second per region. On throttling, wait and retry with backoff
- Narrow the window instead of fetching the full 90 days when the question allows

## Older or deeper data

If a trail delivers to CloudWatch Logs, use Logs Insights on that group with a filter on `eventName`, `userIdentity.arn`, `sourceIPAddress`, or `requestParameters`. If only S3 delivery exists, say that the investigation needs an Athena or similar query that this skill does not run.

## Masking

CloudTrail already hides many secret values, but check before quoting any request or response field. Replace anything that looks like a key, token, or password with a masked placeholder.
