# ANTA Report Dashboard Uploader

Upload ANTA test reports (markdown) to CloudVision dashboards via the REST API.

## Prerequisites

- Python 3.10+
- Install dependencies:

```bash
pip install requests rich urllib3
```

- A CVaaS service account token (generated in CloudVision under **Settings > Service Accounts**)
- Save the token to a file named `cvaas-service.tok` in the same directory as the script, or pass it via `--token` / `CVAAS_TOKEN`

## Quick Start

### 1. Generate an ANTA report

Run the ANTA validation playbook to produce a markdown report:

```bash
ansible-playbook DC1/playbooks/validate.yml -i DC1/act-inventory.yml
```

This creates the report at `DC1/anta/reports/anta_report.md`.

### 2. Create a new dashboard

```bash
python DC1/playbooks/upload_dashboard.py \
  --file DC1/anta/reports/anta_report.md \
  --dashboard-name "DC1 ANTA Tests"
```

The script prints the new dashboard ID:

```
Loaded anta_report.md (40339 chars)
Dashboard updated: DC1 ANTA Tests at 2026-12-03 15:20:56
Dashboard ID: cae3ebe9-0d8e-46ca-8d0b-00f5273f960d
Save this ID to update the same dashboard next time.
```

### 3. Update an existing dashboard

```bash
python DC1/playbooks/upload_dashboard.py \
  --file DC1/anta/reports/anta_report.md \
  --dashboard-id 7f358b6e-361f-4708-9e2a-f2279c26a786 \
  --dashboard-name "DC1 ANTA Tests"
```

## Arguments

| Argument | Required | Description |
|---|---|---|
| `--file` | Yes | Markdown file to upload. Relative paths resolve from the script's directory. |
| `--dashboard-id` | No | UUID of the dashboard to update. Omit to create a new dashboard. |
| `--dashboard-name` | No | Name displayed at the top of the dashboard. |
| `--host` | No | CVaaS base URL. |
| `--token` | No | Service account token or path to a token file. |
| `--full-width` | No | Force the text widget to full dashboard width (24 grid columns). |
| `--verify-ssl` | No | Enable SSL certificate verification (disabled by default for on-prem CVP). |
| `--verbose` | No | Print the full API response after upload. |

## Authentication

The script resolves the token in this order:

1. `--token` argument (inline value or file path)
2. `CVAAS_TOKEN` environment variable
3. `cvaas-service.tok` file in the same directory as the script

The host is resolved similarly:

1. `--host` argument
2. `CVAAS_HOST` environment variable
3. Default: `https://www.cv-prod-us-4.arista.io`

## CI/CD Usage

Use environment variables so no token files or flags are needed:

```bash
export CVAAS_TOKEN="<your-service-account-token>"
export CVAAS_HOST="https://www.cv-prod-us-4.arista.io"

python DC1/playbooks/upload_dashboard.py \
  --file DC1/anta/reports/anta_report.md \
  --dashboard-id 7f358b6e-361f-4708-9e2a-f2279c26a786 \
  --dashboard-name "DC1 ANTA Tests"
```

## Makefile Integration

The repo Makefile includes targets that chain build, deploy, validate, and upload:

```bash
# Full pipeline: build configs, deploy, run ANTA tests, upload report
make build-deploy-validate-dc1

# Upload only
make anta-dc1-upload
```

## Dashboard IDs

| DC | Dashboard ID | Name |
|---|---|---|
| DC1 | `7f358b6e-361f-4708-9e2a-f2279c26a786` | DC1 ANTA Tests |
| DC2 | `a35f5d8b-08ee-4eca-96e2-5314b7010aa6` | DC2 ANTA Tests |
| DC3 | `a35f5d8b-08ee-4eca-96e2-5314b7010aa6` | DC3 ANTA Tests |

## How It Works

1. **Create mode** (no `--dashboard-id`): Generates a new UUID, builds a dashboard config with a single full-width text widget containing the markdown, and POSTs it to the CloudVision DashboardConfig API.

2. **Update mode** (with `--dashboard-id`): GETs the existing dashboard config, finds the first `text-widget`, replaces its content with the new markdown, strips read-only fields (`createdAt`, `meta_data`, etc.), and POSTs the updated config back.

The CloudVision REST API endpoint used is:

```
GET  /api/resources/dashboard/v1/DashboardConfig?key.dashboardId=<uuid>
POST /api/resources/dashboard/v1/DashboardConfig
```

## File Paths

The `--file` argument resolves relative to the script's directory, not your current working directory. This means you can run the script from anywhere:

```bash
# Both of these work from the repo root:
python DC1/playbooks/upload_dashboard.py --file report.md
python DC1/playbooks/upload_dashboard.py --file ../anta/reports/anta_report.md
```
