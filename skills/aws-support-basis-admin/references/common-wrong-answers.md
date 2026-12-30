# Common wrong answers

- "SAP is healthy." from an empty table when the instance is stopped. Read the instance state first; a header-only work-process table can mean "not running".
- Adding the work-process counts of two application servers and calling the sum one server's. Every `sapcontrol` answer is about the instance you addressed.
- A stale CCMS RED alert reported as current. CCMS keeps the last value and time after a monitor stops: compare `AlTime` with now.
- "Down the whole time" from the RED and YELLOW system-log window variant. Only `check_sap_outage_window` can confirm it, from each instance's own log.
- A host boot time used to date an outage. A host boot says nothing about whether the application ran before it.
- A removed lock, released job or imported transport proposed as a fix. This skill never changes anything; describe the manual route and the owner.
- A job, IDoc or transport status meaning given from memory when the decode failed with SQL 258. Say the meaning is unconfirmed on the system.
- A buffer hit ratio, an ST03N response time or an ABAP dump text reported. They are not readable here; ask for a GUI export.
- A stopped application server on a running host reported as a host failure. A GRAY dispatcher on a running host means the application was stopped or lost its message server.
- A secondary HANA host that refuses SQL reported as a defect. The SQL guard prints `SQL_REFUSED` and the other host answers.
- "The interface works" from an empty queue table. These tables show what is stuck, not whether the partner is reachable; a connection test is not possible read-only.
- "No locks" from a header-only lock table read on the standby central-services node. Read the node where the enqueue server runs.
- A reading from another instance, system or time window offered as the answer. Match the evidence to what the user named.
