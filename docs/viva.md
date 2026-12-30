# Viva preparation

- **Virtualization** — A hypervisor normally multiplexes physical hardware into VMs. Here the placement engine simulates reservations and lifecycle events.
- **Resource pooling** — Four hosts supply a shared pool. CPU is overcommitted to 1.5× while RAM remains within physical capacity.
- **Multi-tenancy** — The API derives tenant scope from the authenticated user and rejects cross-tenant access.
- **Self-service** — A tenant can create and control its own VMs through the API and console.
- **Measured service** — Start and stop events determine billable time. The rates are configured in config.json.
- **Elasticity** — Scaling groups add instances when configured demand exceeds the threshold. Actual cloud hosting elasticity depends on the chosen plan.
- **Concurrency** — PostgreSQL uses a transaction-scoped advisory lock for placement and other writes. Local SQLite uses BEGIN IMMEDIATE.
- **Live change** — Change a rate or default policy in config.json, run tests and explain how the configuration affects the next deployment. Follow the contest deadline rules.
