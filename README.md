# Relay · HTTP Load Balancer

Run three independent demo servers and watch a Python reverse proxy distribute real HTTP requests. Use the dashboard to change algorithms, vary backend delay, pause individual nodes and inspect failures.

## Start

Use Python 3.11+ from the repository root.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python run.py
```

Open the [dashboard](http://127.0.0.1:8003/ui/) or [Swagger UI](http://127.0.0.1:8003/docs). Allow up to a few seconds for all three nodes to become ready. Ctrl+C stops the lab. Alternatively run `docker compose up --build`. The container runs the same four processes with only port 8003 published on localhost.

## Experiment

1. Select round robin and send 12 requests. Expect four more completions per healthy node.
2. Switch to weighted round robin and repeat. Expect increments of six, four and two when all nodes are ready.
3. Select least connections and increase the delay to observe active requests. This policy measures outstanding HTTP operations.
4. Select IP hash and send several requests from one browser. Pause the selected node and observe the new destination. Resume it to restore the pool.

Counters accumulate across policy changes. Pausing excludes a node from future selections. Existing requests finish normally.

```mermaid
flowchart LR
  UI[Dashboard] --> Proxy[FastAPI :8003]
  Proxy --> A[Node A :8101]
  Proxy --> B[Node B :8102]
  Proxy --> C[Node C :8103]
```

| Method and path | Purpose |
| --- | --- |
| GET /proxy/hello?delay_ms=150 | Forward to a demo server and identify it in X-Upstream |
| GET /proxy/health | Forward a health request |
| GET /health | Count healthy, enabled nodes |
| GET /api/stats | Inspect cumulative counts and the last 30 completed requests |
| PUT /api/routing | Set policy using `{"policy":"weighted"}` |
| PUT /api/servers/0 | Pause A using `{"enabled":false}`. B and C use indexes 1 and 2. |

The lab accepts GET requests to the two demo paths. It forwards query parameters and returns the response body, status, content type and upstream identity. It retries once on an alternate node for transport errors, timeouts and upstream 5xx responses. A completely unavailable pool returns 503. Probes run every two seconds. Routing state is in memory and requires one proxy worker. The unauthenticated dashboard is intended for local use.

## Code and verification

| Location | Responsibility |
| --- | --- |
| run.py and core/main.py | Process launcher and ASGI entry point |
| load_balancer/pool.py | Scheduling, reservation and per-node state |
| load_balancer/api.py | HTTP forwarding, monitoring, controls and metrics |
| load_balancer/demo.py | Independent demo HTTP server |
| frontend/ | Dashboard HTML, CSS and JavaScript |
| tests/unit/ and tests/integration/ | Scheduling and HTTP behavior |
| benchmarks/distribution.py | Live traffic distribution |

Run `python -m pytest -q` for tests. With the lab running, run `python -m benchmarks.distribution` from a second activated terminal. This sends 120 requests in ten batches of twelve and prints the serving node counts.
