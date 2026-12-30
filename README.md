# NimbusLab

## 1. Project overview

**Name:** [Your full name]  
**University roll number:** [Your roll number]  
**Problem:** 1 Â· NimbusLab

A multi-tenant cloud console for provisioning, metering and managing simulated lab virtual machines.

## 2. System parameters

All values are in [config.json](config.json).

| Parameter | Value |
|---|---|
| Physical hosts | 4 |
| Physical cores per host | 16 |
| RAM per host | 32 GB |
| CPU overcommit | 1.5Ã—, giving 24 vCPU per host |
| RAM overcommit | None |
| Default placement | Best-Fit, switchable to First-Fit |
| CPU billing | â‚¹3 per vCPU-hour |
| RAM billing | â‚¹0.50 per GB-hour |

Best-Fit minimizes the sum of normalized remaining CPU and RAM after placement. First-Fit selects the first suitable host in host ID order. Both prefer already powered hosts. Stopped VMs retain their host association and release reservations. Restart relocates the VM when necessary or returns a capacity error.

## 3. Technical architecture

![Architecture diagram](docs/architecture.png)

| Layer | Planned service | Model and purpose |
|---|---|---|
| Frontend | Vercel | PaaS hosting for the static HTML, CSS and JavaScript console |
| Backend | Render | PaaS hosting for the Python WSGI API and Gunicorn workers |
| Database and storage | Neon PostgreSQL | Managed database PaaS for users, hosts, VMs, events, settings and snapshots |
| Version control | GitHub | SaaS for repository history and deployment integration |
| Simulated infrastructure | Placement engine | IaaS model exposed to tenants through self-service VM requests |

The hosted application is real cloud software. The VM pool is a data simulation and does not provision real machines or charge money. The API is stateless between requests. PostgreSQL transactions and a transaction-scoped advisory lock serialize mutations across workers. Passwords use salted PBKDF2 and signed, expiring bearer tokens identify users. Authorization is enforced on the backend. Local SQLite is for development only.

## 4. Proof of zero cost

This local build used no paid cloud services. No card was entered and no paid plan was started during this build. For deployment, select the free offerings of Vercel, Render and Neon and verify their current terms before proceeding. Update this section with the actual services used and confirm the statement after deployment. Do not enter a card or enable a paid plan.

## 5. Scaling to 800 users

At 800 simultaneous students, the first bottleneck is likely the database connection limit or the serialized placement and overview transactions. The current implementation favors correctness for a small demonstration. Use a pooled Neon connection string, measure connection and lock wait times, and move periodic sampling and autoscaling to a dedicated scheduler. Separate read-only overview queries from mutation transactions, cache short-lived aggregate reads and partition placement locks by resource pool where appropriate. Additional stateless API instances can serve more reads if the hosting plan supports them. CPU and RAM reservations still enforce the fixed simulated host limits. A larger real deployment would require capacity expansion. Free-tier quotas and cold starts can limit availability.

## 6. Setup and API

### Local setup

Python 3.12+ is recommended. Node.js 18+ is optional for UI smoke checks and the static build.

```sh
python server.py
```

Open http://localhost:8000. The local development database is created in data/nimbus.db. Local demo accounts are admin / NimbusAdmin!26, cse1 / NimbusTenant!26, cse2 / NimbusTenant!26 and aiml / NimbusTenant!26. These credentials are for local use only. The sign-in screen offers local demo shortcuts. To use PostgreSQL locally, install requirements.txt and set DATABASE_URL. Environment variables must be set in the shell or hosting dashboard. The app does not automatically load .env.

```sh
python -m unittest discover -s tests -v
node tests/ui-smoke.cjs
```

### Environment variables

Copy the names in [.env.example](.env.example). Keep real values out of Git.

| Variable | Purpose |
|---|---|
| APP_ENV | production requires PostgreSQL and a session secret |
| DATABASE_URL | PostgreSQL connection string with TLS, or sqlite:/// path for local development |
| SESSION_SECRET | At least 32 random characters for token signing |
| ADMIN_PASSWORD | Initial admin password for an empty database |
| TENANT_PASSWORD | Initial demo tenant password when demo mode is enabled |
| DEMO_MODE | true seeds sample users and VMs on first initialization |
| FRONTEND_ORIGINS | Comma-separated allowed browser origins for the separate frontend |
| ROLL_NO | Your university roll number returned by /health |
| NIMBUS_API_BASE | HTTPS backend origin for the Vercel build |
| PORT | Local or hosting port |
| GIT_COMMIT | Optional commit identifier if the host does not supply RENDER_GIT_COMMIT |

Bootstrap passwords are used only on first initialization. Use strong unique secrets. Do not enable demo accounts on an untrusted production environment. If evaluators need access, provision an isolated tenant and share its credentials privately. The Render blueprint enables demo mode for the hackathon walkthrough, so change it to false for a non-demo deployment.

### Deployment

1. Create a public GitHub repository from your own account and commit the project within the contest window. Add your name and roll number to this README.
2. Create a free Neon PostgreSQL project. Copy its pooled TLS connection string into Render's DATABASE_URL secret.
3. Deploy the repository on Render using render.yaml or configure a free Python web service with build command `pip install -r requirements.txt` and start command `gunicorn server:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60`. Set APP_ENV=production, SESSION_SECRET to a random secret, ADMIN_PASSWORD, ROLL_NO and, if using DEMO_MODE=true, TENANT_PASSWORD. Set FRONTEND_ORIGINS to the exact Vercel HTTPS origin. Check /health.
4. Import the same repository into Vercel as an Other project. Set NIMBUS_API_BASE to the Render HTTPS origin. The included build.mjs creates the public directory. Set the frontend origin on Render and redeploy before the deadline if needed.
5. Verify login, VM creation, persistence after restart, /health commit and frontend access. Record the demo and complete the links below. Keep services available through evaluation. Follow the contest rule against redeploying after the deadline.

For a single-origin test, Render also serves the web directory at /. No cloud account was created or deployed as part of this local build.

Official setup references: [Render blueprints](https://render.com/docs/infrastructure-as-code), [Render environment variables](https://render.com/docs/configure-environment-variables), [Vercel configuration](https://vercel.com/docs/project-configuration/vercel-json), [Neon connections](https://neon.com/docs/connect/connection-pooling).

### API endpoints

All /api endpoints except login and public-config require `Authorization: Bearer <token>`. JSON requests use Content-Type application/json. Errors return `{"error":"reason"}`.

| Method and path | Access | Purpose |
|---|---|---|
| GET /health | Public | Status, roll number, problem and deployment commit |
| GET /api/public-config | Public | Local demo availability |
| POST /api/login | Public | Username and password to token and user |
| GET /api/me | Signed in | Current identity |
| GET /api/config | Signed in | System parameters and image catalogue |
| GET /api/overview | Signed in | Scoped dashboard; evaluates groups and records interval snapshots |
| GET /api/hosts | Admin | Live physical and virtual capacity |
| GET /api/vms | Signed in | Scoped VM list |
| POST /api/vms | Signed in | Create VM with name, tenant_id, vcpu, ram and image |
| PATCH /api/vms/{id} | Owner or admin | action=start, stop or terminate |
| PATCH /api/vms/{id} | Admin | action=migrate with target_host |
| GET /api/tenants | Signed in | Visible tenants |
| POST /api/tenants | Admin | Create tenant with name, username and password |
| GET /api/tenants/{id}/bill | Owner or admin | Event-derived usage periods and INR total |
| PATCH /api/policy | Admin | Set policy to best-fit or first-fit |
| POST /api/consolidate | Admin | Pack VMs, power off empty hosts and estimate watts saved |
| GET /api/events | Signed in | Scoped audit log, optional limit up to 200 |
| GET /api/utilization | Admin | Recent persisted host snapshots |
| POST /api/groups | Admin | Create group using VM spec plus threshold, max_vms and demand |
| PATCH /api/groups/{id} | Admin | Set enabled to true or false |
| POST /api/groups/evaluate | Admin | Evaluate scale-out subject to cooldown and capacity |

Example VM body

```json
{"name":"python-lab","tenant_id":"cse-1","vcpu":4,"ram":8,"image":"ubuntu"}
```

Example action bodies

```json
{"action":"stop"}
```

```json
{"action":"migrate","target_host":"host-2"}
```

Billing integrates each VM_STARTED to VM_STOPPED interval, including open intervals up to the current time. Migration does not end a running period. Consolidation uses simulated idle and peak wattage from config.json. Autoscaling uses configured CPU demand divided by running template capacity. It evaluates on dashboard refresh or explicit evaluation, with a cooldown and maximum instance count. Utilization snapshots are captured on requests at the configured interval, so idle periods have gaps.

## 7. Important links

- Live frontend â€” [add deployed URL]
- Backend health â€” [add /health URL]
- Public GitHub repository â€” [add repository URL]
- Demo video â€” [add unlisted video URL]

## 8. Declaration

[Confirm your individual work and understanding before submission.] AI assistance was used for project implementation, tests, documentation and architecture diagram preparation. Update this declaration to accurately reflect your own work and any other tools used.

### Single-origin Vercel deployment

This repository also supports serving the Python API and console together on Vercel. Import the repository using the Flask preset. Set APP_ENV=production, DATABASE_URL to a TLS PostgreSQL connection string, SESSION_SECRET to a random secret of at least 32 characters, ADMIN_PASSWORD to a strong initial password, and ROLL_NO to your roll number. Set DEMO_MODE=false for a private production account. For a controlled hackathon demo, DEMO_MODE=true also requires TENANT_PASSWORD and seeds demo accounts on first initialization. Set these values in the hosting dashboard. The static frontend uses the same origin by default. Verify /health and sign in after deployment. Never commit secrets.
