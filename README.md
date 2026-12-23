# KaiSail B2B Data MCP Server

Give Claude, Cursor, Codex, ChatGPT (via MCP) instant access to **8 daily-refreshed public B2B datasets** — funding leads, AI hiring signals, biotech trials, n8n agencies, VS Code publishers, Atlassian AI apps, NPI clinics and Substack newsletter creators.

- 🆓 **Free tools**: `list_datasets`, `preview_dataset` (25-row CSV sample, no key)
- ⚡ **Paid full data**: `run_actor` runs the matching Apify Store actor (pay-per-result, $3–$4 per 1,000 rows) using your own `APIFY_TOKEN`
- 🔌 **Zero dependencies** beyond `httpx`: plain JSON-RPC over stdio, works with every MCP client

## Tools

| Tool | Auth | What it does |
|---|---|---|
| `list_datasets` | none | Lists all 8 datasets with portal page, free CSV sample, and Apify actor |
| `preview_dataset` | none | Downloads up to 25 preview rows from a dataset's CSV sample |
| `run_actor` | `APIFY_TOKEN` | Runs the full Apify actor and returns up to 200 live rows |

Datasets: `n8n-creators`, `vscode-publishers`, `atlassian-ai-apps`, `biotech-trials`, `ats-hiring-signals`, `us-npi-providers`, `sec-form-d`, `substack-ai-newsletters`.

## Install

```bash
git clone https://github.com/kaisaillabs-byte/kaisail-b2b-intel-mcp
cd kaisail-b2b-intel-mcp
pip install -r requirements.txt
```

### Claude Desktop / Claude Code / Cursor / Codex (stdio)

```json
{
  "mcpServers": {
    "kaisail-b2b-intel": {
      "command": "python3",
      "args": ["-m", "kaisail_b2b_mcp.server"],
      "cwd": "/absolute/path/to/kaisail-b2b-intel-mcp",
      "env": { "APIFY_TOKEN": "your_apify_token_optional" }
    }
  }
}
```

`APIFY_TOKEN` is only required for `run_actor`. Get one at <https://console.apify.com/settings/integrations>. Without it you can still browse every dataset with `list_datasets` and `preview_dataset`.

### Run a quick test

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python3 -m kaisail_b2b_mcp.server
```

## Data & pricing

- Free preview datasets: <https://kaisaillabs-byte.github.io/b2b-ecosystem-intel/>
- Full live APIs: <https://apify.com/kaisail-labs>

## Claude Skill

`claude-skill/SKILL.md` is a ready-to-drop Claude Skill that teaches Claude when and how to use this MCP server.
