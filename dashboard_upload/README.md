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
anta nrfu md-report --md-output dashboard_upload/report.md
```

This creates the report at `DC1/anta/reports/anta_report.md`.

### 2. Create a new dashboard

```bash
python dashboard_upload/upload_dashboard.py \
  --file dashboard_upload/report.md \
  --dashboard-name "ANTA Tests"
```

The script creates the dashboard and saves the ID to `.dashboard-state.json`:

```
Loaded anta_report.md (40339 chars)
Dashboard updated: DC1 ANTA Tests at 2026-12-03 15:20:56
Dashboard ID: cae3ebe9-0d8e-46ca-8d0b-00f5273f960d
Saved to .dashboard-state.json -- next run with the same --dashboard-name will update this dashboard.
```

### 3. Update with new results

Just run the same command again. The script looks up the dashboard ID by name automatically:

```bash
python dashboard_upload/upload_dashboard.py \
  --file dashboard_upload/report.md \
  --dashboard-name "ANTA Tests"
```

```
Loaded anta_report.md (40339 chars)
Found tracked dashboard for "DC1 ANTA Tests" -> cae3ebe9-0d8e-46ca-8d0b-00f5273f960d
Dashboard updated: DC1 ANTA Tests at 2026-12-03 15:21:03
```

You can also pass `--dashboard-id` explicitly to override the lookup.

### 4. List tracked dashboards

```bash
python DC1/playbooks/upload_dashboard.py --list
```

```
Tracked dashboards (.dashboard-state.json):

  DC1 ANTA Tests
    ID:      cae3ebe9-0d8e-46ca-8d0b-00f5273f960d
    Host:    https://www.cv-prod-us-4.arista.io
    Updated: 2026-12-03T15:20:56.017961
```

## Arguments

| Argument | Required | Description |
|---|---|---|
| `--file` | Yes | Markdown file to upload. Relative paths resolve from the script's directory. |
| `--list` | No | List all tracked dashboards and exit. |
| `--dashboard-id` | No | UUID of the dashboard to update. Omit to auto-lookup by name or create new. |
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

python dashboard_upload/upload_dashboard.py \
  --file dashboard_upload/report.md \
  --dashboard-id 7f358b6e-361f-4708-9e2a-f2279c26a786 \
  --dashboard-name "DC1 ANTA Tests"
```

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
# from the repo root:
python dashboard_upload/upload_dashboard.py --file dashboard_upload/report.md
```
