---
name: llm-proxy-server
description: >
  This skill should be used when an agent needs to set up a generic LLM API
  proxy server that forwards client requests to an upstream LLM (OpenAI-compatible)
  while keeping the API key server-side and optionally gating access with a
  proxy password. Provides health check, unlock, chat proxy, and model listing
  endpoints with configurable URL prefix. Ideal for any application needing
  server-side LLM access without exposing API keys to clients.
---

# LLM Proxy Server

A standalone Node.js proxy server that sits between a client application and
an upstream LLM API. Keeps the API key on the server, optionally requires a
proxy password from clients, and provides health/unlock/chat/models endpoints
in OpenAI-compatible format. Endpoint paths are configurable via API_PREFIX.

## Start The Pipeline

1. Install the bundled template:

   ```bash
   python <skill-dir>/scripts/install_pipeline.py --target <project-dir>/tools/llm-proxy
   ```

2. Copy `.env.example` to `.env` and fill in the upstream API URL, key,
   model, optional proxy password, and endpoint prefix.

3. Ensure Node.js 18+ is available (uses native `fetch`).

## Configure

Edit `.env`:

- `LLM_API_URL`: upstream chat completions endpoint (OpenAI-compatible)
- `LLM_API_KEY`: server-side API key (never sent to client)
- `LLM_MODEL`: default model to use if client doesn't specify
- `LLM_PROXY_PASSWORD`: optional password clients must send in the
  `x-proxy-password` header. Leave empty to disable.
- `LLM_PORT`: server port (default 3000)
- `API_PREFIX`: endpoint URL prefix (default `/api/llm`). Set to `/api/ai-coach`
  or any path your client expects.

Backward compatibility: old variable names (`AI_COACH_*`) still work as
fallbacks, so existing `.env` files don't break.

## Run The Proxy

```bash
node scripts/llm-proxy-server.mjs                  # default port 3000
node scripts/llm-proxy-server.mjs --port 8080      # custom port
node scripts/llm-proxy-server.mjs --static ../     # also serve static files
```

## API Endpoints

All endpoints are under the configured `API_PREFIX` (default `/api/llm`):

| Method | Path | Description |
|--------|------|-------------|
| GET | `<prefix>/health` | Health check, returns config status |
| POST | `<prefix>/unlock` | Verify proxy password, return API info |
| POST | `<prefix>` | Proxy chat request to upstream LLM |
| GET | `<prefix>/models` | List available models |

Client usage example:

```javascript
await fetch('/api/llm', {
    method: 'POST',
    headers: {
        'Content-Type': 'application/json',
        'x-proxy-password': 'your-password'
    },
    body: JSON.stringify({
        messages: [{ role: 'user', content: 'Hello' }]
    })
});
```

## Guardrails

- Never commit `.env` with real API keys to version control.
- The proxy password is a lightweight gate, not strong auth. For production,
  add proper authentication.
- The upstream API must be OpenAI-compatible (chat/completions format).
- Node.js 18+ is required for native `fetch`.
- Request bodies are limited to 1MB.
