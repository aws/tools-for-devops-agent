# monday.com

Connect AWS Ops Agent to the monday.com MCP server. Investigations can read boards and items, and create or update items and updates.

Choose one of two ways to authenticate.

## Sign in with OAuth (recommended)

1. Choose **Sign in** when you connect. Ops Agent registers its own client with monday.com (dynamic client registration).
2. Sign in to monday.com. The first time, monday.com may show **Admin approval required** and the redirect URLs. Select **Request approval**, then ask your account admin to approve the connector. This flow is in early access.
3. After approval, start the connection again and select **Authorize**.

The user who connects needs MCP access on the monday.com account. The agent acts as that user and can reach only what that user can reach.

## API token

1. In monday.com, select your profile picture, then **Developers**, then **My access tokens**.
2. Copy your personal API token and paste it when you connect.

A personal token has the same permissions as its owner. Create the token from a dedicated user that can reach only the boards the agent needs. Rotate the token regularly and revoke it when you no longer need it.
