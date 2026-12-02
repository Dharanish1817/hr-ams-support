# UAT and support evidence plan
| ID | Scenario | Expected |
|---|---|---|
| U01 | Employee leave submission / manager approval | Pending becomes approved; employee cannot approve |
| U02 | Incident P1 | Due time = creation + 4 hours |
| U03 | Agent assignment and resolution | Open → assigned → in progress → resolved → closed |
| U04 | Requester attempts support action | 403 |
| U05 | Regression failure | Change stays approved, release denied |
| U06 | Regression passes | Admin may release unique version |
| U07 | Create sanitized knowledge article | Visible to authenticated employees |
| U08 | Requester submits feedback | Stored on resolved incident |

Invite consenting testers only after a secure deployment; use pseudonyms and synthetic workflows. Log actual date, test alias, expected and observed result, and evidence. Open actual GitHub issues only for real findings; record genuine versions and regression results. No real-user deployment, SLA compliance percentage, tickets or release history is claimed yet.
