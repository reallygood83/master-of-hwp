# master-of-hwp-studio

One-click local Studio for `master-of-hwp`: a small CLI, a bundled web UI, and MCP tools that sit on top of the Core API.

```bash
pip install master-of-hwp-studio
mohwp studio
```

The `studio` command starts a local static web UI and prints a Claude Desktop MCP configuration snippet.

## Commands

```bash
mohwp studio --port 8000 --editor-port 7700
mohwp mcp-config
mohwp mcp-serve
```

`mcp-serve` runs the FastMCP server over stdio for Claude Desktop.

## Bring your own API key (BYOK)

AI editing works through three paths, tried in this order:

1. **Personal API key** — click the 🔑 button next to the model selector and
   paste your Anthropic or OpenAI key. The key is stored only in your
   browser's `localStorage`, sent per-request, and never persisted by the
   server. No CLI install or server environment variable needed. This is
   the path that makes hosted (SaaS-style) deployments possible.
2. **CLI subscription** — `claude` / `codex` on PATH (or inside WSL on
   Windows) uses your existing subscription.
3. **Server environment variables** — `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`.

If none are available, a deterministic rule-based fallback keeps the UI
functional.
