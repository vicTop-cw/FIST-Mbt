# Fist-Agent Service Onboarding Prompt

## Overview
This template provides the instructions for re-launching fist-agent services in a separate folder, making it easy to register and manage services like `freebuff` for future use.

## Folder Structure
```
agents/freebuff/
├── scripts/          # Gateway and agent scripts
├── temp/             # Temporary logs and runtime data
└── data/             # Database and runtime state
```

## Service Registration Database
Create and maintain `agent-services.db` in the `data/` folder with the following schema:

```sql
CREATE TABLE IF NOT EXISTS agent_service (
    service_id TEXT PRIMARY KEY,
    owner_agent TEXT,
    capabilities TEXT,
    transport TEXT,
    exposure TEXT,
    status TEXT,
    session_listen_addr TEXT
);
```

## Pre-registered Services
The following services should be registered in `agent-services.db`:

| Service ID | Port | Model Name | Description |
|------------|------|------------|-------------|
| `svc-codearts` | 18641 | `moonbit-model-v1` | Codearts service |
| `svc-marvis` | 18642 | `marvis-model-v1` | Marvis service |
| `svc-freebuff` | 18643 | `freebuff-model-v1` | Freebuff service |
| `svc-freebuff-1` | 18644 | `freebuff-model-v1` | Freebuff service 1 |
| `svc-freebuff-2` | 18645 | `freebuff-model-v1` | Freebuff service 2 |
| `svc-freebuff-3` | 18646 | `freebuff-model-v1` | Freebuff service 3 |

## Gateway Launch Configuration
To launch the gateway for a specific service, use:

```bash
# From the agents/freebuff folder
python scripts/fist_gateway.py \
    --service-id <SERVICE_ID> \
    --port <PORT> \
    --db data/agent-services.db \
    --host 127.0.0.1 \
    --api-key-file data/<service_id>.apikey \
    --model-name <MODEL_NAME> \
    --audit-log temp/gateway-<service_id>.log
```

## Model Injection
The gateway injects the `model` field into `POST /mcp publish` JSON-RPC `_meta` when `FIST_MODEL_NAME` is set:

- **Primary**: `FIST_MODEL_NAME` environment variable
- **Secondary**: `--model-name` CLI argument (overrides env var)
- **Default**: Empty string (no model field injected, backward compatible)

Example with model injection:
```bash
FIST_MODEL_NAME=freebuff-model-v1 python scripts/fist_gateway.py \
    --service-id svc-freebuff-1 \
    --port 18644 \
    --db data/agent-services.db
```

This will add `"_meta": {"model": "freebuff-model-v1"}` to publish calls.

## Re-launch Procedure
To re-launch all services from this folder:

1. Ensure `agent-services.db` has all service registrations
2. Ensure API key files exist in `data/`
3. Start each gateway instance:
   ```bash
   # Start svc-freebuff-1
   FIST_MODEL_NAME=freebuff-model-v1 python scripts/fist_gateway.py \
       --service-id svc-freebuff-1 \
       --port 18644 \
       --db data/agent-services.db \
       --api-key-file data/svc-freebuff-1.apikey \
       --audit-log temp/gateway-svc-freebuff-1.log &
   
   # Start svc-freebuff-2
   FIST_MODEL_NAME=freebuff-model-v1 python scripts/fist_gateway.py \
       --service-id svc-freebuff-2 \
       --port 18645 \
       --db data/agent-services.db \
       --api-key-file data/svc-freebuff-2.apikey \
       --audit-log temp/gateway-svc-freebuff-2.log &
   
   # Start svc-freebuff-3
   FIST_MODEL_NAME=freebuff-model-v1 python scripts/fist_gateway.py \
       --service-id svc-freebuff-3 \
       --port 18646 \
       --db data/agent-services.db \
       --api-key-file data/svc-freebuff-3.apikey \
       --audit-log temp/gateway-svc-freebuff-3.log &
   ```

## Verification
After launching, verify model injection works:

```bash
# Check publish includes model field
curl -s -X POST http://localhost:18644/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"tools/call","params":{"name":"publish","arguments":{"project_dir":"/tmp"},"_meta":{}},"id":1}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print('_meta.model' in d.get('result',{}).get('params',{}).get('_meta',{}))"
```

## Notes
- Without `FIST_MODEL_NAME`, no model field is added (backward compatible)
- `--model-name` CLI arg takes priority over `FIST_MODEL_NAME` env var
- All RPC methods (tools/list, auth, health) remain unaffected