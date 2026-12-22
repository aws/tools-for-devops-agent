# Ordered response plan

Every step changes customer state. Present each as a recommendation for a human to approve.

## 1. Contain

| Situation | Action | Why this first |
|---|---|---|
| Long-term access key | Deactivate the key, do not delete it yet | Stops use now, keeps the record and evidence, and can be undone if the key was wrongly flagged |
| Role session or instance credential | Revoke the role's active sessions with the console revoke-sessions action, which denies sessions issued before the current time | Temporary credentials stay valid until they expire, and disabling a key does not end them |
| Console password exposed | Reset the password and require MFA, and end active sessions | Stops sign-in |
| Root credential | Secure root first: remove root access keys, confirm MFA, and sign-in email | Root cannot be limited by IAM policies in the account |

## 2. Preserve

- Export the CloudTrail timeline you built
- Keep the deactivated key and any unauthorized resources until the review is finished, unless they are costing money or causing harm, in which case snapshot first
- Record who did what and when for the incident record

## 3. Eradicate

Remove, with approval, anything the review found:

- New users, keys, login profiles, roles, and trust changes
- Policy attachments and policy versions that widen access
- Unauthorized compute, functions, and storage, and anything in unfamiliar regions
- Rules in security groups or bucket policies that expose data

Remove persistence before or together with rotating the original key, otherwise the rotation does not end access.

## 4. Recover

1. Create a replacement credential only if long-term credentials are still needed. Prefer a role or short-lived credentials
2. Update every consumer of the old key
3. Confirm the old key shows no use
4. Delete the old key

## 5. Prevent

- Replace long-term keys with roles, instance profiles, or federation
- Add secret scanning to repositories and build logs
- Enable GuardDuty and alerts on key use from new locations
- Add least privilege and conditions so one leaked key cannot reach everything
- Set key rotation and inactivity checks, and schedule a follow-up IAM access review

## Timing guide

| Window | Focus |
|---|---|
| Next hour | Contain and preserve |
| Next day | Review activity, remove persistence, rotate |
| Next week | Prevention work, lessons learned, and a follow-up review for late-arriving events |
