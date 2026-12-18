# Amazon SES deliverability reference

Load this when a step in `SKILL.md` needs an error mapping, exact field values,
thresholds, DNS records, CloudTrail event names, or a remediation command. Confirm field
names against the
[SES API v2 Reference](https://docs.aws.amazon.com/ses/latest/APIReference-V2/Welcome.html).

## Error to layer

| Error | Layer | Check |
|---|---|---|
| `SendingPausedException` (API v2) | Account or configuration set | `GetAccount` `EnforcementStatus` and `SendingEnabled`; then the configuration set's `SendingOptions.SendingEnabled` |
| `AccountSendingPausedException` (API v1) | Account | Sending is disabled for the whole account |
| `ConfigurationSetSendingPausedException` (API v1) | Configuration set | Sending is disabled for the named configuration set |
| `AccountSuspendedException` | Account | Read `EnforcementStatus`; the case is in Support Center |
| `MailFromDomainNotVerifiedException` | Identity, custom MAIL FROM | `MailFromAttributes`: status not `SUCCESS` with `BehaviorOnMxFailure` `REJECT_MESSAGE` |
| `MessageRejected` "Email address is not verified" | Sender identity or sandbox recipient | Read the identities and Region in the error text |
| `TooManyRequestsException`, "Daily message quota exceeded", "Maximum sending rate exceeded" | Quota and rate | `SendQuota`, counted in recipients |
| `NotFoundException` (API v2), `ConfigurationSetDoesNotExist` or `TemplateDoesNotExist` (API v1) | Request | The named configuration set or template doesn't exist in this Region, or the identity's default configuration set was deleted |
| `AccessDeniedException` | IAM | IAM policy, permissions boundary, SCP, or sending authorization policy |

### SMTP replies

| Reply | Layer |
|---|---|
| `454 Throttling failure: Daily message quota exceeded` | Daily quota |
| `454 Throttling failure: Maximum sending rate exceeded` | Sending rate |
| `454 Temporary authentication failure` | Connection encryption or a temporary SES issue |
| `530 Authentication required` | The client didn't authenticate |
| `535 Authentication Credentials Invalid` | Wrong SMTP credentials (not the same as AWS access keys) |
| `554 Access denied: User … is not authorized to perform ses:SendRawEmail` | IAM or sending authorization policy of the SMTP credentials' user |
| `554 Message rejected: Email address is not verified. The following identities failed the check in region …` | An unverified sender in that Region, or (sandbox) an unverified recipient |

Sources: [SendEmail (API v2)](https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_SendEmail.html),
[SMTP response codes](https://docs.aws.amazon.com/ses/latest/dg/troubleshoot-smtp.html),
[Managing configuration sets](https://docs.aws.amazon.com/ses/latest/dg/managing-configuration-sets.html).

## Failing-send branches (Step 3)

- **Sending paused with a healthy account** (`SendingPausedException`,
  `ConfigurationSetSendingPausedException`): find the configuration set in use, which
  is the one the request names (in the API call, the `X-SES-CONFIGURATION-SET` header,
  or another service's setting such as a Cognito user pool's
  `EmailConfiguration.ConfigurationSet`), or else the identity's default
  (`ConfigurationSetName`). Call `GetConfigurationSet`. If `SendingOptions.SendingEnabled`
  is `false`, that is the blocking setting. SES doesn't pause a configuration set by
  itself: an automatic pause is something the customer built (a CloudWatch alarm on a
  reputation metric, an SNS topic, and a Lambda function). Look for such an alarm or
  function and the CloudTrail caller before you attribute a pause to reputation.
- **`MailFromDomainNotVerifiedException`, or sends from a verified, DKIM-passing domain
  are rejected**: read `MailFromAttributes`. A `MailFromDomainStatus` other than `SUCCESS`
  with `BehaviorOnMxFailure` = `REJECT_MESSAGE` rejects every send from that identity.
  SES sets the status from the MX record alone; a missing SPF record is a separate gap.
  - Read DNS only from **public** Route 53 hosted zones in this account. A private zone
    with the same name holds records SES can't see. If no public zone holds the MAIL
    FROM subdomain, report `MailFromDomainStatus` as SES's own result, record the DNS
    read as a gap, and give the expected records for the operator to check.
  - Name each missing record with the exact name, type, and value from "DNS records SES
    expects" below.
  - `FAILED` means SES has stopped looking (after 72 hours in `PENDING` or
    `TEMPORARY_FAILURE`). Publishing the records doesn't clear it: the operator publishes
    them and then restarts the setup, for example by setting the MAIL FROM domain on the
    identity again (command below).
  - Immediate workaround: `BehaviorOnMxFailure` = `USE_DEFAULT_VALUE` (command below,
    which keeps the current MAIL FROM domain). With it, SES sends with an
    `amazonses.com` MAIL FROM, SPF no longer aligns with the From domain, and DMARC
    passes only through DKIM. Recommend it only after checking `DkimAttributes.Status`
    is `SUCCESS` with `SigningEnabled` `true`; otherwise say SES will accept the mail but
    DMARC can still fail.
- **`MessageRejected` "Email address is not verified"**: read the identities and Region
  named in the error. If a sender identity (From, Source, Sender, or Return-Path) isn't
  verified in that Region, that is the cause; verification is separate in each Region.
  If only recipients fail and `ProductionAccessEnabled` is `false`, the sandbox is the
  cause.
- **`AccountSuspendedException` or `AccountSendingPausedException`**: account level. Use
  Step 2's `EnforcementStatus` and `SendingEnabled` findings.
- **Quota errors**: SES counts recipients (To, CC, and BCC), not messages, against both
  limits.
  - "Daily message quota exceeded": compare `SentLast24Hours` with `Max24HourSend`.
  - "Maximum sending rate exceeded": compare the peak per-second rate (CloudWatch `Send`
    metric at its finest period, counted in recipients) with `MaxSendRate`.
  - If `ProductionAccessEnabled` is `false`, the sandbox limits explain both, and the fix
    is to request production access.
- **`NotFoundException` (API v2), or `ConfigurationSetDoesNotExist` or
  `TemplateDoesNotExist` (API v1)**: the configuration set or template the application
  names doesn't exist in this Region. If the application names none, check whether
  `GetConfigurationSet` returns `NotFoundException` for the identity's
  `ConfigurationSetName`: a deleted default configuration set makes every send from the
  identity fail with a bad request error.
- **Errors raised before SES looks at the message**: `AccessDeniedException` or SMTP
  `554 Access denied` comes from an IAM policy, permissions boundary, SCP, or sending
  authorization policy; SMTP `530` or `535` means missing or wrong SMTP credentials.

## Delivery checks (Step 5)

- **Suppression**: SES skips a suppressed address only when its suppression reason is
  enabled for the account (`SuppressionAttributes.SuppressedReasons`) or overridden for
  the configuration set (`SuppressionOptions`). With only `BOUNCE` enabled, an address
  suppressed for `COMPLAINT` is still sent to. Compare each entry's `Reason` with those
  settings, count entries by reason, and look in the event data for bounces with
  `bounceSubType` `OnAccountSuppressionList` and `Suppressed` (see "Suppression" below).
  If the suppression APIs aren't available to you, record a gap and give the command
  below.
- **Authentication**:
  - DKIM: `DkimAttributes.Status` `SUCCESS` with `SigningEnabled` `true`. For Easy DKIM,
    build the CNAME values from `SigningHostedZone` (DNS table below).
  - SPF: SES checks SPF at the MAIL FROM domain. Without a custom MAIL FROM, that's a
    subdomain of `amazonses.com`, where SES publishes SPF, so the From domain needs no
    SPF record for SES mail; SPF then doesn't align with the From domain, and DMARC
    depends on DKIM. With a custom MAIL FROM, read the SPF record on the MAIL FROM
    subdomain.
  - DMARC: read `_dmarc.<From domain>`. If a subdomain has none, read the parent
    (organizational) domain's `_dmarc` record and report that policy, including `sp=`,
    as the one in effect; if the parent zone is in another account, list it under "Not
    checked". DMARC passes when either DKIM or SPF aligns with the From domain. An
    address identity is DMARC-aligned only if its parent domain has DKIM set up or a
    custom MAIL FROM aligns SPF with the From domain.
  - SES doesn't require a DMARC record; a missing one is a deliverability risk, not a
    blocker.
- **Accepted but not sent**: SES can accept a message and then not send it, for example
  when an attachment has a virus (`REJECT` event) or a templated email has invalid
  personalization content (`RENDERING_FAILURE` event). Check whether an enabled event
  destination includes `REJECT`, `RENDERING_FAILURE`, and `DELIVERY_DELAY`; list a
  missing type under "Monitoring gaps", and say the cause shows only in those events or
  the application's logs.
- **Delivery options** on the configuration set: `TlsPolicy` `REQUIRE` drops mail to
  servers without TLS. `MaxDeliverySeconds` (300 to 50,400) ends retries early for
  servers that defer mail; a short value can be deliberate for one-time codes. For
  `SendingPoolName`, call `GetDedicatedIps` with that `PoolName` and read `WarmupStatus`
  and `WarmupPercentage`: `IN_PROGRESS` with a low percentage is a warm-up finding; a
  managed pool returns `WarmupPercentage` -1 and `NOT_APPLICABLE`, which is not a
  finding.
- **Mail lands in spam, at volume**: check "Bulk-sender requirements" below. Record what
  the skill can't see as gaps, such as the spam rate in a provider's postmaster tools
  and whether messages carry a `List-Unsubscribe` header.

## Reputation and tracking checks (Step 6)

- **Rates**: pull `Reputation.BounceRate` and `Reputation.ComplaintRate` from CloudWatch
  (`AWS/SES`). They are fractions: 0.05 is 5% and 0.001 is 0.1%. Compare them with
  "Reputation thresholds" below. With no data, say the rates can't be judged yet; use
  `GetSendStatistics` for history. The complaint rate counts only feedback-loop
  complaints and Gmail sends none, so a low rate doesn't rule out complaints; when mail
  lands in spam, list that under "Not checked".
- **Alarms**: call CloudWatch `DescribeAlarms` and report any alarm on
  `Reputation.BounceRate` or `Reputation.ComplaintRate`, with its threshold and actions.
  No such alarm is a monitoring gap. For an account-level pause, AWS Health records an
  "SES sending paused" event; alerting on that, or polling `EnforcementStatus`, is the
  way to catch it (SES emits no EventBridge event for it).
- **Bounce and complaint tracking**: check `ListConfigurationSets` and
  `GetConfigurationSetEventDestinations`. No enabled event destination with BOUNCE and
  COMPLAINT means SES doesn't publish those events for sends that use the set; they also
  cover only sends that use a configuration set. SES still emails bounces and complaints
  while feedback forwarding is on (`GetEmailIdentity` `FeedbackForwardingStatus`), and
  an identity can have its own SNS topics (API v1 `GetIdentityNotificationAttributes`).
  Say exactly which path is missing.
- **Virtual Deliverability Manager and the Deliverability dashboard** are separate paid
  features. Report VDM from `GetAccount` `VdmAttributes.VdmEnabled`, and the dashboard
  from `GetDeliverabilityDashboardOptions` `DashboardEnabled`, each under its own name.
  `ListRecommendations` returns advisor findings only when VDM is enabled: when it's
  off, report recommendations as "not evaluated", not as "no issues".

## Account (`GetAccount`)

- `EnforcementStatus`: `HEALTHY` (no reputation issues), `PROBATION` (under review; the
  account can still send), `SHUTDOWN` (sending paused by AWS). Read this field for
  enforcement.
- `SendingEnabled`: the account's own on/off switch. It doesn't change when SES pauses
  the account for enforcement.
- `ProductionAccessEnabled`: `false` means the sandbox: verified recipients only, 200
  recipients per 24 hours, 1 per second.
- `SendQuota`: `Max24HourSend`, `MaxSendRate`, `SentLast24Hours`, all in recipients.
- `SuppressionAttributes.SuppressedReasons`: which reasons (`BOUNCE`, `COMPLAINT`) the
  account-level suppression list acts on.
- `VdmAttributes.VdmEnabled`: Virtual Deliverability Manager on or off.
- `Details.ReviewDetails`: `CaseId` and `Status` (`PENDING`, `GRANTED`, `DENIED`,
  `FAILED`) of the latest **production access** request. A sending review is a separate
  Support Center case that AWS opens on the account's behalf.

Sources: [GetAccount](https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_GetAccount.html),
[Sending review process FAQs](https://docs.aws.amazon.com/ses/latest/dg/faqs-enforcement.html),
[Service quotas](https://docs.aws.amazon.com/ses/latest/dg/quotas.html).

## Which identity's settings apply

SES applies the settings of the most specific verified identity: an email address
identity overrides its domain, a subdomain overrides its parent, and an address-level
default configuration set overrides a domain-level one. A default configuration set
isn't applied to mail sent by a delegate sender through sending authorization.

## Configuration set (`GetConfigurationSet`)

- `SendingOptions.SendingEnabled`: `false` pauses every send that uses this
  configuration set, without affecting the rest of the account.
- `ReputationOptions.ReputationMetricsEnabled`: per-configuration-set reputation metrics.
  SES doesn't pause a set by itself; an automatic pause is a customer-built alarm, SNS
  topic, and Lambda function.
- `DeliveryOptions.TlsPolicy`: `REQUIRE` delivers only over TLS.
  `DeliveryOptions.MaxDeliverySeconds`: 300 to 50,400.
  `DeliveryOptions.SendingPoolName`: the dedicated IP pool in use.
- `SuppressionOptions`: overrides the account's suppression reasons for this set.
- The identity's default configuration set is `GetEmailIdentity` → `ConfigurationSetName`.

Sources: [GetConfigurationSet](https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_GetConfigurationSet.html),
[DeliveryOptions](https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_DeliveryOptions.html),
[Automatically pausing email sending for a configuration set](https://docs.aws.amazon.com/ses/latest/dg/monitoring-sender-reputation-pausing-configuration-set.html).

## Identity (`GetEmailIdentity`)

- `VerificationStatus`, `VerifiedForSendingStatus`, `ConfigurationSetName`, `Policies`,
  `FeedbackForwardingStatus`.
- `DkimAttributes`: `Status`, `SigningEnabled`, `SigningAttributesOrigin` (`AWS_SES` for
  Easy DKIM, `EXTERNAL` for BYODKIM), `Tokens`, and `SigningHostedZone`.
- `MailFromAttributes`:
  - `MailFromDomainStatus`: `PENDING` (SES is looking for the MX record for up to 72
    hours), `SUCCESS` (MX record found; SES keeps checking), `TEMPORARY_FAILURE` (SES
    looks again for up to 72 hours), `FAILED` (SES no longer looks; publish the records
    and restart the setup).
  - `BehaviorOnMxFailure`: `USE_DEFAULT_VALUE` sends with an `amazonses.com` MAIL FROM;
    `REJECT_MESSAGE` returns `MailFromDomainNotVerifiedException` and doesn't deliver.
    Either behavior applies in the `PENDING`, `FAILED`, and `TEMPORARY_FAILURE` states.

Sources: [GetEmailIdentity](https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_GetEmailIdentity.html),
[Using a custom MAIL FROM domain](https://docs.aws.amazon.com/ses/latest/dg/mail-from.html).

## Tenants

- `ListTenants` returns each tenant's `SendingStatus`. Report each tenant whose
  `SendingStatus` isn't enabled.
- `GetReputationEntity` (`ReputationEntityType` `RESOURCE`, the tenant as the reference)
  returns `CustomerManagedStatus` and `AwsSesManagedStatus`, which show whether the
  pause is customer-managed or AWS-managed.
- `ListTenantResources` lists the identities, configuration sets, and templates
  associated with a tenant. For a tenant the application names, check all three are
  associated: a send that names a tenant fails if one of them isn't.

Sources: [ListTenants](https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_ListTenants.html),
[GetReputationEntity](https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_GetReputationEntity.html).

## DNS records SES expects

Copy the name, type, and value of a required record exactly when you report it missing.

| Purpose | Name | Type | Value |
|---|---|---|---|
| Custom MAIL FROM (required) | the MAIL FROM subdomain | MX | `10 feedback-smtp.<region>.amazonses.com` |
| Custom MAIL FROM SPF (required for SPF alignment) | the MAIL FROM subdomain | TXT | `"v=spf1 include:amazonses.com ~all"` |
| Easy DKIM (`SigningAttributesOrigin` `AWS_SES`) | `<token>._domainkey.<domain>`, one for each of the three `DkimAttributes.Tokens` | CNAME | `<token>.<SigningHostedZone>`, with `SigningHostedZone` from `GetEmailIdentity` |
| BYODKIM (`SigningAttributesOrigin` `EXTERNAL`) | `<selector>._domainkey.<domain>`, the selector in `DkimAttributes.Tokens` | TXT | `p=<public key>` |

The MAIL FROM subdomain needs exactly one MX record and must not be used to send or
receive mail; SES can take up to 72 hours to detect the record. Replace `<region>` with
the Region you send from, for example `feedback-smtp.eu-west-1.amazonses.com`. Read
records only from public hosted zones; if the DNS is hosted elsewhere, give these
records for the operator to check.

**DMARC (recommended, not required by SES):** a TXT record at `_dmarc.<From domain>`.
The policy is the domain owner's choice; `"v=DMARC1; p=none; rua=mailto:<address>"` is a
monitoring-only starting point. Receivers that find no record at a subdomain use the
organizational domain's record (RFC 7489, section 6.6.3), where `sp=` sets the policy
for subdomains.

The email-receiving MX record, `10 inbound-smtp.<region>.amazonaws.com` on the
receiving domain, is a different record and isn't wrong.

Sources: [Using a custom MAIL FROM domain](https://docs.aws.amazon.com/ses/latest/dg/mail-from.html),
[SES Regions (Easy DKIM)](https://docs.aws.amazon.com/ses/latest/dg/regions.html#region-dkim),
[Publishing an MX record for email receiving](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-mx-record.html).

## Reputation thresholds

| Metric | Keep below | Under review | Sending may be paused |
|---|---|---|---|
| `Reputation.BounceRate` | 2% (0.02) | 5% (0.05) or more | 10% (0.10) or more |
| `Reputation.ComplaintRate` | 0.1% (0.001) | 0.1% (0.001) or more | 0.5% (0.005) or more |

CloudWatch publishes both metrics as fractions: 0.05 is 5% and 0.001 is 0.1%. These
levels come from the Sending review process FAQs; other SES pages give slightly
different numbers, so treat `EnforcementStatus` as the live answer and these as
guidance. The bounce rate counts only hard bounces to unverified domains. The complaint
rate counts only feedback-loop complaints, and Gmail sends none, so a low rate doesn't
rule out complaints. Both use a representative volume, not a fixed window.

Sources: [Sending review process FAQs](https://docs.aws.amazon.com/ses/latest/dg/faqs-enforcement.html),
[Creating reputation monitoring alarms](https://docs.aws.amazon.com/ses/latest/dg/reputationdashboard-cloudwatch-alarm.html).

## Suppression

- The account-level list acts only on the reasons in
  `SuppressionAttributes.SuppressedReasons` (or the configuration set's
  `SuppressionOptions`). An address suppressed for a reason that isn't enabled is still
  sent to.
- Bounce subtypes: `OnAccountSuppressionList` (account list; not counted in the bounce
  rate) and `Suppressed` (global list, which can't be queried; counted in the bounce
  rate).
- The account-level list is **case-sensitive** for API calls: SES stores the address as
  received. A `NotFoundException` for one casing doesn't prove the address isn't
  suppressed; use the casing from the bounce event, or look in
  `aws sesv2 list-suppressed-destinations`.

Sources: [Using the account-level suppression list](https://docs.aws.amazon.com/ses/latest/dg/sending-email-suppression-list.html),
[Event contents (bounce types)](https://docs.aws.amazon.com/ses/latest/dg/event-publishing-retrieving-sns-contents.html).

## CloudTrail event names

`LookupEvents` takes one attribute per call and is rate-limited. Search by `EventName`,
one lookup at a time:

| Setting | Event names |
|---|---|
| Configuration set sending state | `CreateConfigurationSet` (a set created with sending disabled), `PutConfigurationSetSendingOptions`, `UpdateConfigurationSetSendingEnabled` (API v1) |
| Identity's default configuration set | `PutEmailIdentityConfigurationSetAttributes` |
| Custom MAIL FROM | `PutEmailIdentityMailFromAttributes`, `SetIdentityMailFromDomain` (API v1) |
| Account sending | `PutAccountSendingAttributes`, `UpdateAccountSendingEnabled` (API v1) |

## Bulk-sender requirements (mail lands in spam at volume)

Large mailbox providers expect bulk senders to have SPF and DKIM set up, the From
domain aligned with one of them, a published DMARC record, one-click unsubscribe
(`List-Unsubscribe` and `List-Unsubscribe-Post` headers), and a low spam rate as the
provider reports it. The skill can check the DNS and SES parts. It can't see the
provider's spam rate or the message headers, so list those under "Not checked".

## Remediation commands (give these to the operator; don't run them)

- Re-enable a paused configuration set:
  `aws sesv2 put-configuration-set-sending-options --configuration-set-name <name> --sending-enabled --region <region>`
- Re-enable account-level sending turned off in the account (this can't lift an AWS
  pause; for `SHUTDOWN`, reply to the Support Center case AWS opened):
  `aws sesv2 put-account-sending-attributes --sending-enabled --region <region>`
- Stop MAIL FROM rejections while DNS is fixed. Pass the identity's current
  `MailFromAttributes.MailFromDomain`, which keeps the custom MAIL FROM; leaving
  `--mail-from-domain` out removes it instead:
  `aws sesv2 put-email-identity-mail-from-attributes --email-identity <identity> --mail-from-domain <current MAIL FROM domain> --behavior-on-mx-failure USE_DEFAULT_VALUE --region <region>`
- Restart the MAIL FROM setup after `FAILED` (publish the records first): set the MAIL
  FROM domain on the identity again with the same command and the behavior you want.
- Check whether one address is suppressed (exact casing):
  `aws sesv2 get-suppressed-destination --email-address <address> --region <region>`
- Find SES changes in CloudTrail:
  `aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventSource,AttributeValue=ses.amazonaws.com --region <region>`
- Request production access: in the SES console, Account dashboard, request production
  access for each Region you send from.
