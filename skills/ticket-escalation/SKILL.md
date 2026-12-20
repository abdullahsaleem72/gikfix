---
name: ticket-escalation
title: Formal Ticket Drafting & Dispatch
department: General
description: Converts unresolved complaints into structured GIKFix tickets with department and SLA.
triggers: [submit, file, ticket, escalate, worker, technician, dispatch, still broken, failed]
default_priority: Medium
---
## Procedure
1. Confirm concise ticket title (<= 60 chars), detailed description, department, priority tier, and SLA.
2. Check live worker availability via `list_available_workers` before promising dispatch.
3. Present a clear 1-click **Pre-fill Formal Ticket** action (or create via `create_ticket` when explicitly authorized with location details).
