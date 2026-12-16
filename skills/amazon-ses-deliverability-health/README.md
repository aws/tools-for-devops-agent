# Amazon SES Deliverability & Account Health

Finds the Amazon SES layer that blocks or degrades email and reports the field values
that prove it and the exact fix.

> **Disclaimer: sample code.** This skill is a sample, not intended for production use
> without additional review and testing. Validate it in a non-production environment
> first, and review the IAM permissions and behavior against your organization's
> policies before use.

## Purpose

SES can block a send at several layers, and most of them leave the account looking
healthy: an account can be `HEALTHY` with sending enabled while every message from one
identity fails because of a paused configuration set, a custom MAIL FROM domain set to
reject messages, or a paused tenant. This skill maps each SES error to the layer that
causes it, sweeps the account's whole sending path, and reports the blocking setting,
the change that set it, every other blocker, and the fix with exact DNS values or CLI
commands. In chat, it also runs production-readiness reviews and answers "why isn't our
mail arriving?" questions.

## Key Capabilities

- Maps SES API v1 and v2 errors and SMTP replies (sending paused, MAIL FROM not verified,
  unverified address, quota and rate, not found, access denied) to the layer that causes
  them
- Reads account enforcement correctly: `SHUTDOWN` is a pause, `PROBATION` is a review
  that still allows sending, and `SendingEnabled` is the account's own switch
- Checks configuration sets (including an identity's default and sets named per send),
  custom MAIL FROM status (including the `FAILED` state that needs a restart), tenants,
  sending authorization, and the sandbox
- Checks DKIM (Easy DKIM and BYODKIM), SPF at the right domain, DMARC alignment and
  organizational-domain fallback, suppression settings, delivery options, and dedicated
  IP warm-up
- Reviews reputation metrics, reputation alarms, bounce and complaint tracking paths,
  Virtual Deliverability Manager, and the Deliverability dashboard
- Finds the change behind a blocking setting in CloudTrail
- Paces SES API calls and caps the sweep on accounts with many identities, reporting
  what it skipped

## Prerequisites

`AIDevOpsAgentAccessPolicy` already grants most of what the skill reads: the SES
`GetAccount`, `GetEmailIdentity`, `GetConfigurationSet`,
`GetConfigurationSetEventDestinations`, `GetDedicatedIps` and `List*` actions, plus the
CloudWatch, Route 53, CloudTrail `LookupEvents`, Lambda, CloudWatch Logs, and Cognito
reads it uses.

For the rest, set `EnableAmazonSesDeliverabilityHealth` to `true` when you deploy
[devops-agent-skill-policies.yaml](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml).
It adds read-only `ses:GetSuppressedDestination`,
`ses:GetDeliverabilityDashboardOptions`, `ses:GetSendStatistics`,
`ses:GetIdentityNotificationAttributes`, `ses:GetReputationEntity`, and
`ses:GetMultiRegionEndpoint`. Without it, the skill reports those checks under "Not
checked".

## Limitations

- Read-only: the skill never changes SES, DNS, IAM, or CloudWatch settings. It gives
  remediation commands for you to run.
- It reads DNS only from public Route 53 hosted zones in the connected account. For DNS
  hosted elsewhere, it reports SES's own verification result and lists the records to
  check.
- It can't see mailbox-provider data, such as a provider's spam rate, or the headers of
  sent messages.
- The global suppression list can't be queried. Some Agent Spaces don't expose the
  suppression-list APIs to the agent; the skill then reports a gap and gives the CLI
  command.
- On accounts with many identities or configuration sets, the sweep checks the sending
  identity first and at most 50 others of each, and reports the count it skipped.
- Investigations use CloudTrail to find who changed a setting; chat reviews don't, and
  give you the lookup command instead.

## Agent Types

This skill is used by the following agent types:

- **Chat tasks**: production-readiness reviews and questions about undelivered mail
- **Incident RCA**: root cause analysis of failing, rejected, or undelivered SES mail

## Uploading to AWS Ops Agent

To deploy this skill to your Agent Space, use any of three ways:

**Option A: Import from GitHub (recommended)**

If you have a [GitHub connection configured](https://docs.aws.amazon.com/devopsagent/latest/userguide/connecting-to-cicd-pipelines-connecting-github.html) in your Agent Space, you can import this skill directly from the repository. In the Ops Agent web app, go to Settings → Add Skill → Import from repository, then point to the `skills/amazon-ses-deliverability-health` directory. See [Importing a skill from a repository](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#creating-skills) for full instructions.

> **Note:** You cannot connect the `aws` GitHub organization directly because the GitHub connection setup requires admin rights on the organization. Instead, connect your personal GitHub account and select any repository from it during the connection setup. Once a GitHub connection is established, you can import skills from any public repository, including this one, even if it wasn't selected during the connection setup.

**Option B: Upload as a zip file**

1. Zip the `amazon-ses-deliverability-health/` directory (only including allowed extensions):

   ```bash
   cd skills
   zip -r amazon-ses-deliverability-health.zip amazon-ses-deliverability-health/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
   ```

2. In the AWS Ops Agent web app, navigate to the **Skills** page.
3. Click **Add skill** → **Upload skill**.
4. Drag and drop the `amazon-ses-deliverability-health.zip` file (max 6 MB).
5. Select the agent types: **Chat tasks** and **Incident RCA**.
6. Click **Upload**.

**Option C: Upload via the Asset API**

Use the AWS Ops Agent Asset API to manage skills programmatically, for example from a CI/CD pipeline. Assign the skill to the `CHAT` and `INCIDENT_RCA` agent types. See [Managing a skill end-to-end](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-managing-assets.html#managing-a-skill-end-to-end) for the full API workflow.

For more details, see [Uploading a skill](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#creating-skills) in the AWS Ops Agent User Guide.

## How to Use This Skill

### Chat

- "Review our Amazon SES setup in us-east-1 and tell me what we must fix before we move to production."
- "Why are customers not receiving our password-reset emails?"
- "Our bounce-rate alarm fired. Is our sending account at risk?"

### Investigation

- "Every email our app sends from our verified email address in us-east-1 now fails with a sending-paused error. Find the root cause."
- "Sends from addresses on our verified domain in eu-west-1 are rejected and never delivered, even though the domain shows as verified and DKIM passes."
- "Our app logs MessageRejected: Email address is not verified for some customers. Find out why."

## Related

- [service-quota-check](../service-quota-check/): AWS service-quota and API throttling across services. This skill covers SES sending quota and rate errors.
- [aws-health-events](../aws-health-events/): AWS Health events, including the "SES sending paused" event AWS records when it pauses an account.

## Owner

Maintained by [@jainam1992](https://github.com/jainam1992).

## References

- [Amazon SES API v2 Reference](https://docs.aws.amazon.com/ses/latest/APIReference-V2/Welcome.html)
- [Sending review process FAQs](https://docs.aws.amazon.com/ses/latest/dg/faqs-enforcement.html)
- [Using a custom MAIL FROM domain](https://docs.aws.amazon.com/ses/latest/dg/mail-from.html)
- [Managing configuration sets](https://docs.aws.amazon.com/ses/latest/dg/managing-configuration-sets.html)
- [Using the account-level suppression list](https://docs.aws.amazon.com/ses/latest/dg/sending-email-suppression-list.html)
