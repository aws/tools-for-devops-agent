# System log, alerts, buffers and profile parameters

Use for what happened before a stop, current CCMS alerts, memory and paging counters, and runtime or profile parameter values. Every check is defined once, here. Send as described in `run-protocol.md`.

### `check_sap_system_log`
The log is read from the instance you address. `ABAPReadSyslog` returns the whole local log, newest line first; it can span weeks and overflow the 24,000-character cap. Always filter. It lists only that instance's log; to see another server, run it there.
Default: severity RED and YELLOW, newest first, at most 60 lines.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> ABAPReadSyslog); RC=$?
printf '%s\n' "$OUT" | sed -E 's/[[:space:]]+/ /g' | awk '/^(OK|FAIL)/ || /^Time, Typ/ || /, (RED|YELLOW)[ \t]*$/' | cut -c1-220 | head -n 60
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
```
Variant, one day or hour, RED and YELLOW only (for errors in a period; **not** for checking whether the server was down or started: use `check_sap_outage_window`). `<log_prefix>` is the start of the timestamp, for example `2026 11 06` for a day or `2026 11 06 21` for an hour (digits and single spaces only):
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> ABAPReadSyslog); RC=$?
printf '%s\n' "$OUT" | sed -E 's/[[:space:]]+/ /g' | awk '/^(OK|FAIL)/ || /^Time, Typ/ || (/^<log_prefix>/ && /, (RED|YELLOW)[ \t]*$/)' | cut -c1-220 | head -n 80
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
```
Variant, newest 40 lines of any severity (to see what happened right before a stop):
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> ABAPReadSyslog); RC=$?
printf '%s\n' "$OUT" | sed -E 's/[[:space:]]+/ /g' | awk '/^(OK|FAIL)/ {print; next} /^Time, Typ/ {h=1; print; next} h && n<40 {print; n++}' | cut -c1-220
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
```
Read it: the columns are `Time, Typ, Client, User, Tcode, MNo, Text, Severity`. `MNo` is the message number; `interpretation.md` lists the ones seen. Group repeated lines (the same message from every work process at the same second) into one finding with a count. Names in the `User` column are customer data. Report the time window the output covers ("lines from <first date> to <last date>"), because the log is cut at its own size, not at a date.

### `check_sap_outage_window` (new: was the application server down for a whole window?)
Answers "was this application server down the whole time between two times?" and "when was it started in that window?". It reads every severity, not only RED and YELLOW. Use it whenever an outage is dated; the RED/YELLOW time-window variant of `check_sap_system_log` below cannot show a start, because a start writes GRAY and GREEN lines. Name every application host in one approval; the script finds the ABAP instances on each host. `<window_start>` and `<window_end>` are in the log's own format, `YYYY MM DD HH:MM:SS` (digits, single spaces and colons), for example `2026 11 06 21:07:00`.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
for d in /usr/sap/<SAP_SID>/D[0-9][0-9]; do
  [ -d "$d" ] || continue; nr=$(printf '%s' "$d" | tail -c 2)
  OUT=$(sc $nr ABAPReadSyslog); RC=$?
  L=$(printf '%s\n' "$OUT" | sed -E 's/[[:space:]]+/ /g' | grep -E '^[0-9]{4} [0-9]{2} [0-9]{2} ')
  echo "=== instance $nr: log covers (oldest .. newest) ==="
  printf '%s\n' "$L" | tail -n 1 | cut -c1-19; printf '%s\n' "$L" | head -n 1 | cut -c1-19
  W=$(printf '%s\n' "$L" | awk -v a='<window_start>' -v b='<window_end>' 'substr($0,1,19) >= a && substr($0,1,19) <= b')
  echo "=== instance $nr: log lines in the window: $(printf '%s' "$W" | grep -c .) ==="
  echo "=== instance $nr: start markers in the window (Q00 Q01 IM1 IM3 S00 Q4E) ==="
  printf '%s\n' "$W" | awk -F', ' '$6=="Q00" || $6=="Q01" || $6=="IM1" || $6=="IM3" || $6=="S00" || $6=="Q4E"' | cut -c1-200 | head -n 30
  echo "=== instance $nr: stop markers in the window (Q1V R0R Q0E IM2 Q41) ==="
  printf '%s\n' "$W" | awk -F', ' '$6=="Q1V" || $6=="R0R" || $6=="Q0E" || $6=="IM2" || $6=="Q41"' | cut -c1-200 | head -n 30
  echo "___RC=${RC}___"
done
```
Read it: no start markers and a log that covers the window means "down the whole window on this instance (confirmed from the system log)". Any start marker means the instance was started in the window; give its time. A log whose oldest line is newer than the window start cannot confirm the early part; say so.
- **A start is not always logged as `Q00`.** Any of `Q00`, `Q01` (several at once), `IM1`, `IM3`, `S00`, `Q4E` is a start (`interpretation.md` section 3). A start without `Q00` is not a sign that the log misses starts.
- Rules for dating the outage itself are in `app-down-investigation.md` section 2.1.

### `check_sap_ccms_alert_tree`, `check_sap_st03n_workload` (alias)
The raw alert tree is far too large: each row carries a long tool-call string and a long ID column. The raw output can reach the 24,000-character cap after a few subtrees. This version strips those columns and keeps the rows that are RED or YELLOW. `check_sap_st03n_workload` never returned ST03N data; it is this check.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> GetAlertTree); RC=$?
printf '%s\n' "$OUT" | sed -E 's/TCODE=[^,]*//g; s/, MTSYSID=[^,]*$//; s/[[:space:]]+/ /g' | awk '/^(OK|FAIL)/ || /^name, parent/ || /, (RED|YELLOW), /' | cut -c1-220 | head -n 60
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
```
Variant, find one node by a word in its name (GREEN and GRAY rows too, long columns stripped). `<subtree_word>` is a word in the node names, for example `Filesystems`, `Memory`, `Paging`, `Swap`, `Dialog` (letters, digits and `_`). **Limit:** for `Filesystems` the variant returns the header and the node's own row only, not the rows below it, because a child row does not contain the parent's name.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> GetAlertTree); RC=$?
printf '%s\n' "$OUT" | sed -E 's/TCODE=[^,]*//g; s/, MTSYSID=[^,]*$//; s/[[:space:]]+/ /g' | awk '/^(OK|FAIL)/ || /^name, parent/' | cut -c1-200
printf '%s\n' "$OUT" | grep -F -- '<subtree_word>' | sed -E 's/TCODE=[^,]*//g; s/, MTSYSID=[^,]*$//; s/[[:space:]]+/ /g' | cut -c1-200 | head -n 60
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
```
Read it: the columns are `name, parent, ActualValue, description, Time, AnalyseTool, VisibleLevel, HighAlertValue, AlDescription, AlTime, Tid`. For example, `OperatingSystem` can have parent 0, `Filesystems` parent 1 and `/usr/sap/trans` parent 2, and the `Freespace` rows under each filesystem carry that filesystem's row number. A RED row high in the tree summarises RED rows below it. `AlDescription` and `AlTime` say what raised the alert and when. An alert value can be old: compare `AlTime` with now before you call it current. Negative free-space values reported on every refresh point to a monitor that cannot read those mounts, not to a full disk (a hypothesis; say so). The tree reads CCMS data of the addressed instance.

### `check_sap_buffer_statistics`
This is not ST02. It returns the CCMS counters whose names mention swap, page, heap, roll or buffer: operating-system memory and paging, and ABAP memory areas. Real buffer hit ratios and swaps need ST02 or ST10 in the GUI. Say so in the answer.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> GetAlertTree); RC=$?
printf '%s\n' "$OUT" | sed -E 's/TCODE=[^,]*//g; s/, MTSYSID=[^,]*$//; s/[[:space:]]+/ /g' | awk -F', *' '/^(OK|FAIL)/ {print; next} /^name, parent/ {print; next} tolower($1) ~ /(buffer|hit ratio|swap|roll|page|extended memory|heap)/' | cut -c1-160 | head -n 60
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
```
Key memory parameters, each read with `ParameterValue` and, when the runtime read fails, with the profile files (same fallback as `check_sap_profile_parameters`). The list keeps `ztta/roll_area` and `ztta/roll_extension`. A parameter that `ParameterValue` cannot read and that no profile sets (for example `ztta/roll_area`) prints "the kernel default applies" from the fallback.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
P=/usr/sap/<SAP_SID>/SYS/profile
echo "=== key memory parameters ==="
for p in rdisp/wp_no_dia rdisp/wp_no_btc em/initial_size_MB em/max_size_MB ztta/roll_area ztta/roll_extension abap/heap_area_total abap/heap_area_dia abap/heap_area_nondia; do
  printf '%s = ' "$p"
  R=$(sc <SAP_NR> "ParameterValue $p" | grep -v -E '^$|^[0-9]{2}\.[0-9]{2}\.[0-9]{4}|^ParameterValue$|^OK$' | head -n 2)
  case "$R" in
    FAIL*) echo "NOT_AVAILABLE_AT_RUNTIME ($R)"
      F=$(grep -h -v '^[[:space:]]*#' "$P/DEFAULT.PFL" "$P"/<SAP_SID>_*<SAP_NR>_* 2>/dev/null | grep -i -F -- "$p" | grep -v -i -E 'passw|secret|token' | head -n 2)
      if [ -n "$F" ]; then echo "  profile files: $F"; else echo "  not set in DEFAULT.PFL or the instance profile: the kernel default applies"; fi;;
    *) echo "$R";;
  esac
done
```
Read it: values such as `Swap Free`, `Pages In`/`Pages Out`, `HeapTotal` and `RollTime` are counters of the addressed instance and host. The parameters show how much extended memory, roll and heap the instance may use. `NOT_AVAILABLE_AT_RUNTIME` with "the kernel default applies" means the parameter is not set in the default or instance profile; it does not mean the parameter does not exist (`edge-cases.md`). A GRAY row with a value of `-` is a monitor that is not collecting; do not read it as zero. `em/initial_size_MB` differed between the two application servers (different host sizes); report each server's own value. The counters list can include a RED node such as `Buffers` whose alert text is an old threshold breach (`0 % < 60 %`, with its own alert time); read the alert time before you call it current.

### `check_sap_profile_parameters`
`sapcontrol GetEnvironment` returns the environment variables of the admin user (PATH, HOME, library paths), not profile parameters. This check asks for each parameter by name with `ParameterValue`, falls back to the profile files when the runtime read fails, and reads the profile files.
`<parameter_names>` is a space-separated list of at most 10 names (default `rdisp/wp_no_dia rdisp/wp_no_btc rdisp/wp_no_vb rdisp/wp_no_vb2 rdisp/wp_no_spo rdisp/max_wprun_time em/initial_size_MB em/max_size_MB login/fails_to_user_lock`, the key parameters; `abap/heap_area_total` and `ztta/roll_area` are in the buffer statistics check). `rdisp/max_wprun_time` can return `FAIL: Invalid parameter` when no profile sets it; it stays in the list because the fallback then reports "the kernel default applies", which is itself the answer to "what is the maximum request runtime". `<parameter_filter>` is one word to search in the files (an empty string shows every non-comment line, capped at 80).
The profile directory is often a symbolic link, and `ls -l` on the link prints one line and no file names. The listing below therefore uses a trailing slash.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
P=/usr/sap/<SAP_SID>/SYS/profile
echo "=== runtime values, with profile-file fallback ==="
for p in <parameter_names>; do
  printf '%s = ' "$p"
  R=$(sc <SAP_NR> "ParameterValue $p" | grep -v -E '^$|^[0-9]{2}\.[0-9]{2}\.[0-9]{4}|^ParameterValue$|^OK$' | head -n 2)
  case "$R" in
    FAIL*) echo "NOT_AVAILABLE_AT_RUNTIME ($R)"
      F=$(grep -h -v '^[[:space:]]*#' "$P/DEFAULT.PFL" "$P"/<SAP_SID>_*<SAP_NR>_* 2>/dev/null | grep -i -F -- "$p" | grep -v -i -E 'passw|secret|token' | head -n 2)
      if [ -n "$F" ]; then echo "  profile files: $F"; else echo "  not set in DEFAULT.PFL or the instance profile: the kernel default applies"; fi;;
    *) echo "$R";;
  esac
done
echo "=== profile directory ==="; ls -l "$P/" 2>&1 | cut -c1-160 | head -n 40
echo "=== DEFAULT.PFL ==="
grep -v '^[[:space:]]*#' "$P/DEFAULT.PFL" 2>/dev/null | grep -v -i -E 'passw|secret|token' | grep -i -- '<parameter_filter>' | head -n 80
echo "=== instance profile ==="
for f in "$P"/<SAP_SID>_*<SAP_NR>_*; do [ -f "$f" ] && { echo "--- $f"; grep -v '^[[:space:]]*#' "$f" | grep -v -i -E 'passw|secret|token' | grep -i -- '<parameter_filter>' | head -n 80; }; done
```
Environment of the SAP admin user (useful to confirm `SAPSYSTEMNAME`, `dbms_type`, `DIR_LIBRARY` and the library path, not profile values). It prints `PATH`, `USER`, `HOST`, `HOSTNAME`, `SAPSYSTEMNAME`, `DIR_LIBRARY`, `LD_LIBRARY_PATH` and `dbms_type`:
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
sc <SAP_NR> GetEnvironment | grep -E '^(SAPSYSTEMNAME|SAPSYSTEM|dbms_type|DIR_LIBRARY|DIR_INSTANCE|LD_LIBRARY_PATH|PATH|USER|HOSTNAME|HOST)=' | grep -v -i -E 'passw|secret|token' | cut -c1-200 | head -n 20
```
Read it:
- **Format of `ParameterValue`.** A successful call prints a blank line, a timestamp line (`DD.MM.YYYY HH:MM:SS`), a line `ParameterValue`, a line `OK`, a blank line, then the value on its own line. A failed call prints a blank line, the timestamp, `ParameterValue` and `FAIL: Invalid parameter`. The `grep -v` removes the blank, timestamp, `ParameterValue` and `OK` lines, so what is left is the value or the `FAIL:` line. The directory value `DIR_TRANS` came back as a line starting with `/`.
- Compare the runtime value with the profile value. They differ when a profile was edited after the instance started (the instance then still runs the old value) or when the value was changed dynamically.
- `FAIL: Invalid parameter` means `ParameterValue` has no value for that name. This happens for parameters that no profile file sets (for example `rdisp/max_wprun_time` and `ztta/roll_area`): the kernel default applies and the runtime value is not readable here. It can also mean a misspelled name: check the spelling first, then the fallback line.
- Lines containing `passw`, `secret` or `token` are dropped on purpose. Do not widen the filter.
- A profile file name is `<SID>_<instance name>_<host>`. The glob matches the instance number; confirm in the directory listing that exactly one file matched.
