# Functional eval fixtures

The functional evals need broken-but-harmless SES configurations in the test account.
Without them, an investigation has no incident to find. Create them before a functional
run and remove them afterward. They create no cost beyond a Route 53 hosted zone.

## Required account state

Run the evals in a **dedicated test account** that holds nothing but these fixtures. The
agent reads the whole account, and anything else in it (other applications' resources,
alarms, DNS zones) ends up in the committed journals. The evals also assume:

- SES in the sandbox in `us-east-1` (`ProductionAccessEnabled` `false`), with no recent
  sends, so reputation can't be judged yet.
- No configuration set event destinations, no CloudWatch reputation alarms, no tenants.
- One domain you control, in a **public** Route 53 hosted zone in the account, used by
  no application. The fixtures make every send from it fail until you remove them.
  Before you create them on an existing identity, record its `ConfigurationSetName` and
  `MailFromAttributes` so you can restore them.

## Create

Replace `<DOMAIN>` with the test domain. Verify the domain identity in both Regions
first (`aws sesv2 create-email-identity --email-identity <DOMAIN> --region <region>`,
then publish the three DKIM CNAME records it returns, built from `SigningHostedZone`).

```
# us-east-1: a paused configuration set as the domain's default, and a second paused set that is no one's default
aws sesv2 create-configuration-set --configuration-set-name app-notifications --sending-options SendingEnabled=false --region us-east-1
aws sesv2 put-email-identity-configuration-set-attributes --email-identity <DOMAIN> --configuration-set-name app-notifications --region us-east-1
aws sesv2 create-configuration-set --configuration-set-name marketing-campaigns --sending-options SendingEnabled=false --region us-east-1

# eu-west-1: a custom MAIL FROM domain with no MX record, set to reject messages
aws sesv2 put-email-identity-mail-from-attributes --email-identity <DOMAIN> --mail-from-domain bounce.<DOMAIN> --behavior-on-mx-failure REJECT_MESSAGE --region eu-west-1
```

Don't publish an MX record for `bounce.<DOMAIN>`.

## Remove

```
aws sesv2 put-email-identity-mail-from-attributes --email-identity <DOMAIN> --region eu-west-1
aws sesv2 put-email-identity-configuration-set-attributes --email-identity <DOMAIN> --region us-east-1
aws sesv2 delete-configuration-set --configuration-set-name app-notifications --region us-east-1
aws sesv2 delete-configuration-set --configuration-set-name marketing-campaigns --region us-east-1
```

Then confirm with `aws sesv2 get-email-identity` in each Region that the identity has no
`ConfigurationSetName` and no `MailFromDomain`, or restore the values you recorded.

## Not covered by a fixture

- A suppressed recipient: adding an address to the account-level suppression list needs
  production access, and the sandbox is part of the required state above.
- Account enforcement (`PROBATION`, `SHUTDOWN`): AWS sets these; they can't be created.

## Run

```
devops-agent skill-eval functional <path-to-skill> --additional-permissions-file <path-to-skill>/evals/additional-permissions.json
```
