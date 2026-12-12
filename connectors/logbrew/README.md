# LogBrew

LogBrew is error monitoring, log management and APM in one tool. This connector lets the agent read the same production data your team sees: error issues with their stack traces, the logs and traces around them, metrics, and the release that shipped each change.

Choose one of the two ways to connect.

## Sign in with LogBrew

1. In the connection form, choose the sign-in option.
2. Sign in to LogBrew and select the projects the agent can read.
3. Leave **Also allow it to change data in the selected projects and create new projects** cleared. The agent then reads only, and a tool that changes data returns `insufficient_scope`.

To end the connection, remove it in LogBrew under **Settings** > **MCP connections**.

## Connect with a project read key

A read key reads one project and cannot change anything. Use one when the connection must reach a single project only.

1. In LogBrew, open the project and select **API Keys**.
2. Choose **Read key (reads this project)** and select **Create Key**. LogBrew shows the key once, so copy it.
3. In the connection form, enter the key as **Project read key**.

To end the connection, revoke the key.

## Example prompts

- Which new errors started after the last release, and which users did they reach?
- Show the logs and the slow spans around the most frequent error in the last hour.
- Did the error rate of the checkout service change after the deploy at 14:00 UTC?

## Let the agent change things in LogBrew

With the sign-in option, you can also allow changes. The agent can then resolve, reopen, archive, prioritize and assign issues. Three tools remove data or access: `issues_archive`, `projects_keys_revoke` and `projects_sample_data_remove`. Require approval for them in AWS Ops Agent (formerly AWS DevOps Agent).

For more detail, see the [LogBrew MCP server documentation](https://docs.logbrew.co/guides/mcp). The full tool list is in the [operation reference](https://github.com/LogBrewCo/mcp#operation-reference).
