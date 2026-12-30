# HANA credentials: three supported modes

**Connection map first.** If the map records an hdbuserstore key, the mode is Mode 1: use that key and do not ask. Ask which mode applies only when the map has no key. Do not choose for the user and do not create credentials. Never ask the user to paste a password into chat and never print one. In every mode the agent sends only the scripts below: no secret value passes through the agent. Load the Mode 2 and Mode 3 scripts only when the map has no key.

Replace `<SQL>` in the scripts below with one statement from `references/check-*.md`.

## Mode 1: hdbuserstore key (preferred)
The DBA creates the key once on the HANA host as `<hana_sid>adm`, in interactive mode so the password never reaches a command line (SAP KB 2773109):

```
hdbuserstore -i SET <USERSTORE_KEY> <hana_host>:3<HANA_NR>15 <MONITOR_USER>      # multi-tenant: <host>:3<nr>15@<TENANT>
```

Then use the wrapper from `run-protocol.md`. No secret reaches a command line, the SSM command history or CloudTrail. The agent must not run `hdbuserstore SET`. To check that a key exists, use only the filtered listing in `connection-map.md` section 3. The first `hdbsql` call with a key also answers it: `-10104 Invalid value for KEY` means the key does not exist for that OS user.

## Mode 2: AWS Secrets Manager secret
Secret JSON: `{"username": "...", "password": "..."}`; `"user"` is also accepted, and `"host"` plus `"port"` become the `-n host:port` flag.

- The **instance role of the HANA host** needs `secretsmanager:GetSecretValue` on that secret. The agent's own role does not, and the agent never calls `get_secret_value` itself.
- The host fetches the secret, so it never passes through the agent, SSM parameters or CloudTrail command text.
- Cost: `hdbsql` receives `-u USER -p PASSWORD` as arguments, so the password is visible in `ps` on the HANA host while the statement runs. Tell the user before you propose the call and offer Mode 1 as the better option.
- The host needs `python3` and the AWS CLI.

```
q() { printf '%s' "$1" | sed "s/'/'\\\\''/g"; }
qq() { printf "'%s'" "$(q "$1")"; }
SQL=$(cat <<'SQLEOF'
<SQL>
SQLEOF
)
command -v python3 >/dev/null 2>&1 || { echo 'python3 needed on the host to parse the secret' >&2; exit 7; }
SECRET=$(aws secretsmanager get-secret-value --secret-id '<SECRET_NAME_OR_ARN>' --query SecretString --output text) || { echo 'secret fetch failed (instance role needs secretsmanager:GetSecretValue)' >&2; exit 7; }
HU=$(printf %s "$SECRET" | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d.get("username") or d.get("user",""))')
HP=$(printf %s "$SECRET" | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d.get("password",""))')
HN=$(printf %s "$SECRET" | python3 -c 'import sys,json;d=json.load(sys.stdin);h=d.get("host","");p=d.get("port","");print((h+":"+str(p)) if h and p else "")')
unset SECRET
NFLAG=''; [ -n "$HN" ] && NFLAG="-n $HN"
INNER="hdbsql $NFLAG -u $(qq "$HU") -p $(qq "$HP") -j -A $(qq "$SQL")"
su - <hana_sid>adm -c "$INNER"
```

For a tenant add `-d <TENANT>` before `-j`.

## Mode 3: customer-owned script on the host
Use when the customer has its own mechanism (CyberArk, HashiCorp Vault, a wrapper). The script on the HANA host prints the `hdbsql` authentication flags and nothing else, for example `-U SOMEKEY`. It runs as root through SSM and its output goes into the `hdbsql` command. Flag values must not contain spaces. Ask the user for the absolute path.

```
q() { printf '%s' "$1" | sed "s/'/'\\\\''/g"; }
qq() { printf "'%s'" "$(q "$1")"; }
SQL=$(cat <<'SQLEOF'
<SQL>
SQLEOF
)
AUTH=$(<ABSOLUTE_PATH_OF_CUSTOMER_SCRIPT>) || { echo 'credential script failed' >&2; exit 7; }
INNER="hdbsql $AUTH -j -A $(qq "$SQL")"
su - <hana_sid>adm -c "$INNER"
```

## Rules for every mode
- Use a dedicated monitoring user with the minimum grants (README, "Set up the HANA monitoring user"). Do not use `SYSTEM`.
- In multi-tenant systems, queries about tenant data need `-d <TENANT>`. System-wide `SYS.M_*` views also work against the tenant.
- If authentication fails, stop. Do not retry in a loop: repeated failures lock the monitoring user. Report the error once and ask the DBA.
- `sapcontrol` runs as `<sid>adm` through `su -` and needs no password. Never put a password on a command line.
