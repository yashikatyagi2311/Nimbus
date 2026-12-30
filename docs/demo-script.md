# Demo recording guide · 2–3 minutes

Use your deployed app and /health URL. Record your own screen and narration, then upload as an unlisted YouTube video or a Drive file with evaluator view access.

| Time | Show | Talking points |
|---|---|---|
| 0:00–0:20 | Sign in and overview | NimbusLab simulates an IaaS provider for lab groups. Four hosts have 16 physical cores, 24 virtual CPUs and 32 GB RAM each. |
| 0:20–0:45 | Create a VM | Select tenant, OS, CPU and RAM. Best-Fit picks a host. Show a deliberately oversized request and its exact rejection. |
| 0:45–1:10 | Stop, start and migrate | Stopping releases resources. Restart can relocate. Migration checks target capacity and records an event. |
| 1:10–1:35 | Billing and tenant login | Show event-derived running periods and simulated INR charges. Sign in as a tenant to demonstrate isolation. |
| 1:35–2:00 | Automation | Consolidate hosts and show estimated watts saved. Create a scaling group with demand above threshold. Evaluate and show the event log. |
| 2:00–2:20 | Architecture and health | Show the diagram, PostgreSQL persistence and /health commit. Explain the first bottleneck at 800 users. |

For a newly created scaling group, the first evaluation may be delayed by the configured cooldown. Prepare the group ahead of recording or wait for the cooldown.
