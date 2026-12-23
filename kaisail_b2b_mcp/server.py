#!/usr/bin/env python3
"""KaiSail B2B Data MCP server (stdio, JSON-RPC 2.0, zero third-party deps).

Gives Claude Desktop, Claude Code, Cursor, Codex and any MCP client instant access to
8 daily-refreshed public B2B datasets: free preview rows from the KaiSail portal plus
full pay-per-result runs of the matching Apify Store actors.

Env:
  APIFY_TOKEN   (optional) Your Apify API token. Required only for the run_actor tool.
  KAISAIL_API_BASE (optional) override for testing.
"""
import csv
import io
import json
import os
import sys
from urllib.parse import urlencode

import httpx

VERSION = "1.0.0"
PROTOCOL = "2024-11-05"
PORTAL = "https://kaisaillabs-byte.github.io/b2b-ecosystem-intel"
APIFY_API = "https://api.apify.com/v2"

DATASETS = {
    "n8n-creators": {
        "title": "Verified n8n AI Automation Agencies & Top Workflow Creators",
        "portal_page": f"{PORTAL}/verified-n8n-ai-automation-agencies.html",
        "csv_sample": f"{PORTAL}/samples/verified-n8n-ai-automation-agencies-sample.csv",
        "actor": "n8n-templates-scraper",
        "actor_id": "wmfU9JrdDmgODeuE3",
        "actor_url": "https://apify.com/kaisail-labs/n8n-templates-scraper",
        "example_input": {"searchQuery": "ai agent", "onlyVerifiedCreators": True, "maxItems": 40},
        "good_for": "Finding AI automation agencies / creators, their websites, paid templates and view traction.",
    },
    "vscode-publishers": {
        "title": "VS Code & Cursor (OpenVSX) AI / MCP Extension Publishers",
        "portal_page": f"{PORTAL}/vscode-openvsx-mcp-ai-publishers.html",
        "csv_sample": f"{PORTAL}/samples/vscode-openvsx-mcp-ai-publishers-sample.csv",
        "actor": "vscode-marketplace-scraper",
        "actor_id": "tneMq6yJlVNap9HSd",
        "actor_url": "https://apify.com/kaisail-labs/vscode-marketplace-scraper",
        "example_input": {"searchQuery": "mcp", "registry": "both", "sortBy": "installs", "maxItems": 40},
        "good_for": "Devtool vendors, technical recruiters and partnership teams tracking AI coding extension publishers.",
    },
    "atlassian-ai-apps": {
        "title": "Atlassian Marketplace Paid B2B AI Apps & Vendors",
        "portal_page": f"{PORTAL}/atlassian-b2b-ai-saas-vendors.html",
        "csv_sample": f"{PORTAL}/samples/atlassian-b2b-ai-saas-vendors-sample.csv",
        "actor": "atlassian-marketplace-scraper",
        "actor_id": "vyYXiij42JO9E2vF4",
        "actor_url": "https://apify.com/kaisail-labs/atlassian-marketplace-scraper",
        "example_input": {"searchQuery": "ai", "cost": "paid", "maxItems": 40},
        "good_for": "Market research on Jira/Confluence AI apps, installs, ratings and vendors.",
    },
    "biotech-trials": {
        "title": "Recruiting Industry-Sponsored Clinical Trials & Contacts",
        "portal_page": f"{PORTAL}/recruiting-biotech-clinical-trial-sponsors.html",
        "csv_sample": f"{PORTAL}/samples/recruiting-biotech-clinical-trial-sponsors-sample.csv",
        "actor": "clinical-trials-biotech-leads",
        "actor_id": "EaD1a9LpnRiIjkOk4",
        "actor_url": "https://apify.com/kaisail-labs/clinical-trials-biotech-leads",
        "example_input": {"searchQuery": "oncology", "onlyIndustrySponsors": True, "requireDirectEmail": True, "maxItems": 35},
        "good_for": "CRO sales, biotech recruiters and lab suppliers finding pharma sponsors with active trials.",
    },
    "ats-hiring-signals": {
        "title": "Live Multi-ATS Tech Hiring, Compensation & Stack Buying Signals",
        "portal_page": f"{PORTAL}/ats-b2b-tech-hiring-stack-signals.html",
        "csv_sample": f"{PORTAL}/samples/ats-b2b-tech-hiring-stack-signals-sample.csv",
        "actor": "ats-hiring-signals-scraper",
        "actor_id": "ERLoxB0XBEPfQGOyt",
        "actor_url": "https://apify.com/kaisail-labs/ats-hiring-signals-scraper",
        "example_input": {"boards": ["ashby:linear", "greenhouse:cloudflare", "lever:palantir"], "maxItems": 45},
        "good_for": "Technographic buying signals: which companies are hiring for AI, GCP, Kubernetes, Salesforce.",
    },
    "us-npi-providers": {
        "title": "US Healthcare NPI Providers & Oncology Clinics",
        "portal_page": f"{PORTAL}/us-healthcare-npi-provider-contacts.html",
        "csv_sample": f"{PORTAL}/samples/us-healthcare-npi-provider-contacts-sample.csv",
        "actor": "npi-healthcare-provider-leads",
        "actor_id": "U2uE3Djy01p1L4Hnn",
        "actor_url": "https://apify.com/kaisail-labs/npi-healthcare-provider-leads",
        "example_input": {"specialty": "Oncology", "state": "FL", "entityType": "organization", "maxItems": 40},
        "good_for": "Healthcare SaaS, medical billing and EHR vendors building callable provider lists.",
    },
    "sec-form-d": {
        "title": "Recent SEC EDGAR Form D Private Fundraising Leads",
        "portal_page": f"{PORTAL}/sec-edgar-formd-fundraising-leads.html",
        "csv_sample": f"{PORTAL}/samples/sec-edgar-formd-fundraising-leads-sample.csv",
        "actor": "sec-edgar-formd-fundraising-leads",
        "actor_id": "bcOGvtveqtimsKgfg",
        "actor_url": "https://apify.com/kaisail-labs/sec-edgar-formd-fundraising-leads",
        "example_input": {"daysBack": 7, "maxItems": 35},
        "good_for": "Sales teams and consultants finding companies that just raised money (earliest public signal).",
    },
    "substack-ai-newsletters": {
        "title": "Substack AI Newsletter & Creator Sponsor Leads",
        "portal_page": f"{PORTAL}/substack-ai-newsletter-creator-leads.html",
        "csv_sample": f"{PORTAL}/samples/substack-ai-newsletter-creator-leads-sample.csv",
        "actor": "substack-newsletter-leads",
        "actor_id": "6pcCesrUJHHMn0ts9",
        "actor_url": "https://apify.com/kaisail-labs/substack-newsletter-leads",
        "example_input": {"query": "ai", "maxItems": 40},
        "good_for": "Sponsorship and partnership prospecting: finding niche newsletter creators and audience signals.",
    },
}

TOOLS = [
    {
        "name": "list_datasets",
        "description": "List the 8 live KaiSail B2B datasets (free preview CSV + pay-per-result Apify actor for each).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "preview_dataset",
        "description": "Download free preview rows (up to 25) from a KaiSail dataset sample CSV. No API key needed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dataset": {"type": "string", "enum": list(DATASETS.keys()), "description": "Dataset key from list_datasets."},
                "rows": {"type": "integer", "minimum": 1, "maximum": 25, "default": 10},
            },
            "required": ["dataset"],
        },
    },
    {
        "name": "run_actor",
        "description": "Run a KaiSail Apify actor to pull fresh full data (pay-per-result on Apify). Requires APIFY_TOKEN env var. Returns the dataset rows.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dataset": {"type": "string", "enum": list(DATASETS.keys())},
                "input": {"type": "object", "description": "Optional actor input override; defaults to the dataset's example_input."},
                "max_rows": {"type": "integer", "minimum": 1, "maximum": 200, "default": 50},
                "wait_sec": {"type": "integer", "minimum": 10, "maximum": 300, "default": 120},
            },
            "required": ["dataset"],
        },
    },
]


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def tool_result(text: str, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def call_tool(name: str, args: dict) -> dict:
    if name == "list_datasets":
        out = {k: {kk: v[kk] for kk in ("title", "portal_page", "csv_sample", "actor", "actor_url", "good_for")} for k, v in DATASETS.items()}
        return tool_result(json.dumps(out, indent=2, ensure_ascii=False))
    if name == "preview_dataset":
        ds = args.get("dataset")
        if ds not in DATASETS:
            return tool_result(f"Unknown dataset '{ds}'. Use list_datasets.", True)
        rows = max(1, min(25, int(args.get("rows", 10))))
        url = DATASETS[ds]["csv_sample"]
        try:
            r = httpx.get(url, timeout=20.0, follow_redirects=True)
            r.raise_for_status()
        except Exception as e:
            return tool_result(f"Failed to fetch preview CSV: {e}", True)
        reader = list(csv.reader(io.StringIO(r.text)))
        if not reader:
            return tool_result("Empty CSV", True)
        header, body = reader[0], reader[1:1 + rows]
        lines = [",".join(header)] + [",".join(row) for row in body]
        return tool_result(
            f"Dataset: {DATASETS[ds]['title']}\nSource: {DATASETS[ds]['portal_page']}\n"
            f"Full data (pay-per-result): {DATASETS[ds]['actor_url']}\n\n" + "\n".join(lines)
        )
    if name == "run_actor":
        ds = args.get("dataset")
        if ds not in DATASETS:
            return tool_result(f"Unknown dataset '{ds}'. Use list_datasets.", True)
        tok = os.environ.get("APIFY_TOKEN")
        if not tok:
            return tool_result(
                "APIFY_TOKEN is not set. Create a free token at https://console.apify.com/settings/integrations "
                f"and add it to your MCP config env. Free preview rows are available via preview_dataset. "
                f"Portal: {DATASETS[ds]['portal_page']}", True,
            )
        actor_id = DATASETS[ds]["actor_id"]
        payload = args.get("input") or DATASETS[ds]["example_input"]
        wait = max(10, min(300, int(args.get("wait_sec", 120))))
        max_rows = max(1, min(200, int(args.get("max_rows", 50))))
        h = {"Authorization": f"Bearer {tok}"}
        try:
            r = httpx.post(f"{APIFY_API}/acts/{actor_id}/runs", headers=h, params={"waitForFinish": wait}, json=payload, timeout=wait + 30)
            r.raise_for_status()
            run = r.json().get("data", {})
            if run.get("status") not in ("SUCCEEDED",):
                return tool_result(f"Run status: {run.get('status')} (runId {run.get('id')}). Try again with a longer wait_sec or check Apify console.", True)
            ds_id = run.get("defaultDatasetId")
            items = httpx.get(f"{APIFY_API}/datasets/{ds_id}/items", headers=h, params={"limit": max_rows, "clean": "true"}, timeout=30).json()
            return tool_result(
                f"Run SUCCEEDED (${run.get('usageTotalUsd', 0):.5f} usage). {len(items)} rows (showing up to {max_rows}):\n"
                + json.dumps(items, ensure_ascii=False)[:60000]
            )
        except httpx.HTTPStatusError as e:
            return tool_result(f"Apify API error {e.response.status_code}: {e.response.text[:300]}", True)
        except Exception as e:
            return tool_result(f"run_actor failed: {e}", True)
    return tool_result(f"Unknown tool '{name}'", True)


def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params") or {}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "kaisail-b2b-intel", "version": VERSION},
        }}
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        res = call_tool(params.get("name"), params.get("arguments") or {})
        return {"jsonrpc": "2.0", "id": mid, "result": res}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"resources": []}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"prompts": []}}
    if mid is None:
        return None
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main():
    log(f"KaiSail B2B Data MCP server v{VERSION} ready on stdio ({len(DATASETS)} datasets)")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception as e:
            log("bad json:", e)
            continue
        try:
            resp = handle(msg)
        except Exception as e:
            log("handler error:", e)
            resp = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": str(e)}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
