# ANTA Report Dashboard Uploader

Upload ANTA test reports (markdown) to CloudVision dashboards via the REST API.

The script tracks dashboard IDs automatically by name -- you only need `--dashboard-name` and `--file`. Run the same command after every test cycle and the dashboard updates in place.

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
anta nrfu md-report --md-output report.md
```

This creates the ANTA report  `report.md`.

### 2. Upload the report

```bash
python dashboard_upload/upload_dashboard.py \
  --file dashboard_upload/report.md \
  --dashboard-name "ANTA Tests"
```

**First run** -- no dashboard exists yet, so the script creates one and saves the ID:

```
Loaded anta_report.md (40339 chars)
Dashboard updated: ANTA Tests at 2026-12-03 15:20:56
Dashboard ID: cae3ebe9-0d8e-46ca-8d0b-00f5273f960d
Saved to .dashboard-state.json -- next run with the same --dashboard-name will update this dashboard.
```

**Every run after that** -- same command, the script finds the saved ID by name and updates the existing dashboard:

```
Loaded anta_report.md (40339 chars)
Found tracked dashboard for "ANTA Tests" -> cae3ebe9-0d8e-46ca-8d0b-00f5273f960d
Dashboard updated: ANTA Tests at 2026-12-03 15:21:03
```

That's it. No need to copy or remember dashboard IDs.

### 3. Upload reports for multiple DCs

Each `--dashboard-name` is tracked independently, so you can manage multiple dashboards:

```bash
python dashboard_upload/upload_dashboard.py \
  --file dashboard_upload/report.md \
  --dashboard-name "ANTA Tests"

python dashboard_upload/upload_dashboard.py \
  --file dashboard_upload/report2.md \
  --dashboard-name "ANTA Tests 2"

python dashboard_upload/upload_dashboard.py \
  --file dashboard_upload/report3.md \
  --dashboard-name "ANTA Tests 3"
```

### 4. List tracked dashboards

```bash
python dashboard_upload/upload_dashboard.py --list
```

```
Tracked dashboards (.dashboard-state.json):

  ANTA Tests
    ID:      cae3ebe9-0d8e-46ca-8d0b-00f5273f960d
    Host:    https://www.cv-prod-us-4.arista.io
    Updated: 2026-12-03T15:20:56.017961

  ANTA Tests 2
    ID:      a35f5d8b-08ee-4eca-96e2-5314b7010aa6
    Host:    https://www.cv-prod-us-4.arista.io
    Updated: 2026-12-03T15:22:10.483201
```

## How the Name-Based Tracking Works

The script keeps a local file called `.dashboard-state.json` (next to the script, gitignored) that maps each `--dashboard-name` to a CloudVision dashboard ID.

| When you run with... | What happens |
|---|---|
| `--dashboard-name "X"` (first time) | Creates a new dashboard, saves `"X" -> <new-id>` to state file |
| `--dashboard-name "X"` (again) | Looks up `"X"` in state file, updates that dashboard |
| `--dashboard-name "Y"` | Different name = different dashboard (tracked separately) |
| `--dashboard-id <uuid>` | Skips the lookup, uses the explicit ID directly (also saves it to state if `--dashboard-name` is set) |

You never need to pass `--dashboard-id` in normal use. It exists only as an override -- for example, to adopt a dashboard that was created manually in CloudVision.

## Arguments

| Argument | Required | Description |
|---|---|---|
| `--file` | Yes | Markdown file to upload. Relative paths resolve from the script's directory. |
| `--dashboard-name` | Recommended | Name of the dashboard. Used to track the dashboard ID across runs. |
| `--list` | No | List all tracked dashboards and exit. |
| `--dashboard-id` | No | Override: use this specific dashboard ID instead of looking up by name. |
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

# Same command in every pipeline run -- creates on first run, updates after that
python dashboard_upload/upload_dashboard.py \
  --file dashboard_upload/report.md \
  --dashboard-name "ANTA Tests"
```

## How It Works

1. **Create** (name not in state file): Generates a new UUID, builds a dashboard with a single full-width text widget containing the markdown, POSTs it to the CloudVision DashboardConfig API, and saves the name-to-ID mapping.

2. **Update** (name found in state file): GETs the existing dashboard config by ID, finds the first `text-widget`, replaces its markdown content, strips read-only fields (`createdAt`, `meta_data`, etc.), and POSTs the updated config back.

CloudVision REST API endpoints used:

```
GET  /api/resources/dashboard/v1/DashboardConfig?key.dashboardId=<uuid>
POST /api/resources/dashboard/v1/DashboardConfig
```

## File Paths

The `--file` argument resolves relative to the script's directory, not your current working directory. This means you can run the script from anywhere:

```bash
# From the repo root:
python dashboard_upload/upload_dashboard.py --file dashboard_upload/report.md
```
