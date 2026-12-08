# GetSampledRequests limits

## Hard limits

- Retention is about the previous 3 hours.
- MaxItems is 1 to 500.
- AWS samples from among the first 5,000 matching requests in the window.
- If more than 5,000 requests arrive before the window ends, the returned time window may be shorter than requested.

## Correct use in daily reports

- Use samples as recent examples only.
- Always state the effective sample window.
- Pair samples with CloudWatch metrics for the full day.
- Request rule metric names that exist on the Web ACL visibility config.
