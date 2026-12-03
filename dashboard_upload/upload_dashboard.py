#!/usr/bin/env python3
"""
Upload ANTA test reports (markdown) to a CloudVision dashboard.

Supports two modes:
  - Create: omit --dashboard-id to create a new dashboard with a text widget.
  - Update: provide --dashboard-id to update an existing dashboard's text widget.

Usage:
    # Create a new dashboard
    python upload_dashboard.py --file report.md --dashboard-name "ANTA Report"

    # Update an existing dashboard
    python upload_dashboard.py --file report.md --dashboard-id <uuid> --dashboard-name "ANTA Report"

Environment variables (used as fallbacks):
    CVAAS_TOKEN  Service account token or path to token file.
    CVAAS_HOST   CVaaS base URL (e.g. https://www.cv-prod-us-4.arista.io).
"""

import argparse
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

import requests
import urllib3
from rich.console import Console

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

console = Console()

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_HOST = "https://www.cv-prod-us-4.arista.io"
DEFAULT_TOKEN_FILE = "cvaas-service.tok"
STATE_FILE = SCRIPT_DIR / ".dashboard-state.json"

READONLY_FIELDS = {
    "createdAt", "createdBy", "metaData",
    "lastUpdated", "lastUpdatedBy",
    "created_at", "created_by", "meta_data",
    "last_modified_at", "last_modified_by",
}

API_BASE = "/api/resources/dashboard/v1/DashboardConfig"


def load_state():
    """Load the dashboard state file."""
    if STATE_FILE.is_file():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state):
    """Write the dashboard state file."""
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def save_dashboard_id(name, dashboard_id, host):
    """Record a dashboard name -> id mapping in the state file."""
    state = load_state()
    state[name] = {"dashboard_id": dashboard_id, "host": host, "updated_at": datetime.now().isoformat()}
    save_state(state)


def lookup_dashboard_id(name):
    """Look up a dashboard ID by name from the state file."""
    state = load_state()
    entry = state.get(name)
    if entry:
        return entry["dashboard_id"]
    return None


def list_dashboards():
    """Print all tracked dashboards."""
    state = load_state()
    if not state:
        console.print("[dim]No tracked dashboards. Create one with --dashboard-name.[/]")
        return
    console.print(f"[bold]Tracked dashboards[/] ({STATE_FILE.name}):\n")
    for name, entry in state.items():
        did = entry["dashboard_id"]
        updated = entry.get("updated_at", "unknown")
        host = entry.get("host", "unknown")
        console.print(f"  [cyan]{name}[/]")
        console.print(f"    ID:      {did}")
        console.print(f"    Host:    {host}")
        console.print(f"    Updated: {updated}\n")


def resolve_path(path_str):
    """Resolve a path relative to the script directory if not absolute."""
    p = Path(path_str)
    if p.is_absolute():
        return p
    candidate = SCRIPT_DIR / p
    if candidate.exists():
        return candidate
    return p


def resolve_token(token_arg):
    """Resolve the token value from argument, env var, or default file."""
    raw = token_arg or os.environ.get("CVAAS_TOKEN") or DEFAULT_TOKEN_FILE
    path = resolve_path(raw)
    if path.is_file():
        return path.read_text(encoding="utf-8").strip()
    return raw


def resolve_host(host_arg):
    """Resolve host from argument or env var."""
    return host_arg or os.environ.get("CVAAS_HOST") or DEFAULT_HOST


def strip_readonly(obj):
    """Recursively remove read-only fields from a dict/list."""
    if isinstance(obj, dict):
        for key in list(obj.keys()):
            if key in READONLY_FIELDS:
                del obj[key]
            else:
                strip_readonly(obj[key])
    elif isinstance(obj, list):
        for item in obj:
            strip_readonly(item)


def get_widgets(cfg):
    """Extract the widget list from a dashboard config."""
    widgets = cfg.get("widgets")
    if isinstance(widgets, dict) and "values" in widgets:
        return widgets["values"]
    if isinstance(widgets, list):
        return widgets
    return []


def set_widgets(cfg, widget_list):
    """Set the widget list in the API's expected wrapper format."""
    cfg["widgets"] = {"values": widget_list}


def build_text_widget(markdown, widget_id=None, full_width=True):
    """Build a text-widget dict for a markdown report."""
    return {
        "id": widget_id or str(uuid.uuid4()),
        "name": "",
        "position": {"x": 0, "y": 0},
        "dimensions": {"width": 24 if full_width else 12, "height": 30},
        "type": "text-widget",
        "inputs": json.dumps({"textContent": markdown}),
        "location": "main",
        "parent": "",
    }


def api_get(host, dashboard_id, headers, verify_ssl):
    """GET an existing dashboard config."""
    url = f"{host}{API_BASE}?key.dashboardId={dashboard_id}"
    resp = requests.get(url, headers=headers, verify=verify_ssl, timeout=30)
    if resp.status_code != 200:
        console.print(f"[red]GET failed ({resp.status_code})[/]: {resp.text}")
        sys.exit(1)
    data = resp.json()
    return data.get("value", data)


def api_post(host, cfg, headers, verify_ssl):
    """POST a dashboard config (create or update)."""
    url = f"{host}{API_BASE}"
    resp = requests.post(url, headers=headers, json=cfg, verify=verify_ssl, timeout=30)
    return resp


def update_dashboard(md_text, dashboard_id, dashboard_name, host, headers, verify_ssl, full_width, verbose):
    """Fetch an existing dashboard and update its text widget."""
    cfg = api_get(host, dashboard_id, headers, verify_ssl)

    if dashboard_name:
        cfg["name"] = dashboard_name

    if "key" not in cfg:
        cfg["key"] = {"dashboardId": dashboard_id}

    widgets = get_widgets(cfg)
    text_widget = next((w for w in widgets if w.get("type") == "text-widget"), None)

    if text_widget is None:
        console.print("[yellow]No text widget found -- appending one.[/]")
        widgets.append(build_text_widget(md_text, full_width=full_width))
        set_widgets(cfg, widgets)
    else:
        raw_inputs = text_widget.get("inputs", "{}")
        inputs = json.loads(raw_inputs) if isinstance(raw_inputs, str) and raw_inputs.strip() else raw_inputs
        inputs["textContent"] = md_text
        text_widget["inputs"] = json.dumps(inputs)
        if full_width:
            text_widget["dimensions"] = {"width": 24, "height": 30}
            text_widget["position"] = {"x": 0, "y": 0}

    strip_readonly(cfg)

    resp = api_post(host, cfg, headers, verify_ssl)
    log_result(resp, dashboard_name or dashboard_id, verbose)

    if resp.status_code == 200 and dashboard_name:
        save_dashboard_id(dashboard_name, dashboard_id, host)


def create_dashboard(md_text, dashboard_name, host, headers, verify_ssl, verbose):
    """Create a new dashboard with a single text widget."""
    dashboard_id = str(uuid.uuid4())
    cfg = {
        "key": {"dashboardId": dashboard_id},
        "name": dashboard_name or "ANTA Report",
        "description": "",
        "widgets": {
            "values": [build_text_widget(md_text)],
        },
    }

    resp = api_post(host, cfg, headers, verify_ssl)
    log_result(resp, dashboard_name or "New Dashboard", verbose)

    if resp.status_code == 200:
        name = dashboard_name or "ANTA Report"
        save_dashboard_id(name, dashboard_id, host)
        console.print(f"[cyan]Dashboard ID: {dashboard_id}[/]")
        console.print(f"[dim]Saved to {STATE_FILE.name} -- next run with the same --dashboard-name will update this dashboard.[/]")


def log_result(resp, label, verbose):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if resp.status_code == 200:
        console.print(f"[green]Dashboard updated: {label} at {ts}[/]")
        if verbose:
            console.print(json.dumps(resp.json(), indent=2))
    else:
        console.print(f"[red]POST failed for {label} at {ts}[/]")
        console.print(f"Status: {resp.status_code}")
        console.print(f"Response: {resp.text}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Upload ANTA test reports (markdown) to a CloudVision dashboard.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  %(prog)s --file report.md --dashboard-name "ANTA Report"
  %(prog)s --file report.md --dashboard-id <uuid> --dashboard-name "ANTA Report"
  CVAAS_TOKEN=<token> %(prog)s --file report.md --dashboard-name "ANTA Report"
        """,
    )
    parser.add_argument("--file", default=None, help="Markdown file to upload (resolved relative to script directory).")
    parser.add_argument("--list", action="store_true", help="List all tracked dashboards and exit.")
    parser.add_argument("--dashboard-id", default=None, help="Dashboard ID to update. Omit to create a new dashboard.")
    parser.add_argument("--dashboard-name", default=None, help="Name shown at the top of the dashboard.")
    parser.add_argument("--host", default=None, help=f"CVaaS base URL (env: CVAAS_HOST, default: {DEFAULT_HOST}).")
    parser.add_argument("--token", default=None, help=f"Service account token or token file path (env: CVAAS_TOKEN, default: {DEFAULT_TOKEN_FILE}).")
    parser.add_argument("--full-width", action="store_true", help="Force the text widget to full dashboard width (24 columns).")
    parser.add_argument("--verify-ssl", action="store_true", help="Enable SSL certificate verification.")
    parser.add_argument("--verbose", action="store_true", help="Print the full API response.")

    args = parser.parse_args()

    if args.list:
        list_dashboards()
        sys.exit(0)

    if not args.file:
        parser.error("--file is required (unless using --list)")

    token = resolve_token(args.token)
    if not token:
        console.print("[red]No token provided. Set --token, CVAAS_TOKEN, or place cvaas-service.tok next to this script.[/]")
        sys.exit(1)

    host = resolve_host(args.host)
    verify_ssl = args.verify_ssl

    md_path = resolve_path(args.file)
    if not md_path.is_file():
        console.print(f"[red]File not found: {md_path}[/]")
        sys.exit(1)

    md_text = md_path.read_text(encoding="utf-8")
    console.print(f"[dim]Loaded {md_path.name} ({len(md_text)} chars)[/]")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    dashboard_id = args.dashboard_id
    if not dashboard_id and args.dashboard_name:
        dashboard_id = lookup_dashboard_id(args.dashboard_name)
        if dashboard_id:
            console.print(f"[dim]Found tracked dashboard for \"{args.dashboard_name}\" -> {dashboard_id}[/]")

    if dashboard_id:
        update_dashboard(md_text, dashboard_id, args.dashboard_name, host, headers, verify_ssl, args.full_width, args.verbose)
    else:
        create_dashboard(md_text, args.dashboard_name, host, headers, verify_ssl, args.verbose)


if __name__ == "__main__":
    main()
