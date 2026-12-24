import asyncio
import logging
from collections import deque
from contextlib import asynccontextmanager, suppress
from time import perf_counter

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel

from .pool import Policy, Pool, Server

logger = logging.getLogger("uvicorn.error")


class Routing(BaseModel):
    policy: Policy


class Availability(BaseModel):
    enabled: bool


def create_app(transport=None):
    pool = Pool([Server(f"Node {letter}", f"http://127.0.0.1:{8101+i}", weight)
                 for i, (letter, weight) in enumerate(zip("ABC", (3, 2, 1)))])
    events = deque(maxlen=30)
    totals = {"requests": 0, "success": 0, "errors": 0}

    async def probe(client, node):
        try:
            result = await client.get(node.url + "/health", timeout=0.7)
            node.healthy = result.status_code == 200 and result.json().get("server") == node.name
        except (httpx.HTTPError, ValueError, AttributeError):
            node.healthy = False

    async def check_all(client):
        await asyncio.gather(*(probe(client, node) for node in pool.servers))

    async def monitor(client):
        while True:
            await asyncio.sleep(2)
            await check_all(client)

    @asynccontextmanager
    async def lifespan(app):
        async with httpx.AsyncClient(timeout=2, transport=transport, trust_env=False) as client:
            app.state.client = client
            await check_all(client)
            task = asyncio.create_task(monitor(client))
            try:
                yield
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(title="Load Balancer Lab", lifespan=lifespan)

    @app.get("/health")
    async def health():
        return {"ready": sum(s.ready for s in pool.servers)}

    @app.get("/api/stats")
    async def stats():
        return {**totals, "policy": pool.policy, "events": list(events),
                "servers": [{"id": i, "name": s.name, "weight": s.weight,
                             "healthy": s.healthy, "enabled": s.enabled,
                             "active": s.active, "completed": s.completed,
                             "failures": s.failures} for i, s in enumerate(pool.servers)]}

    @app.put("/api/routing")
    async def routing(body: Routing):
        pool.configure(body.policy)
        return {"policy": pool.policy}

    @app.put("/api/servers/{index}")
    async def availability(index: int, body: Availability):
        if not 0 <= index < len(pool.servers):
            raise HTTPException(404, "Unknown server")
        node = pool.servers[index]
        node.enabled = body.enabled
        node.credit = 0
        return {"enabled": node.enabled}

    @app.get("/proxy/{path:path}")
    async def proxy(path: str, request: Request):
        """Forward a GET to one healthy demo upstream. Try one alternate on failure."""
        if path not in {"hello", "health"}:
            raise HTTPException(404, "Choose hello or health")
        start = perf_counter()
        totals["requests"] += 1
        attempts = []
        status = 503
        upstream = None
        for _ in range(2):
            node = pool.reserve(request.client.host, attempts[-1] if attempts else None)
            if node is None:
                break
            attempts.append(node.name)
            try:
                result = await request.app.state.client.get(
                    f"{node.url}/{path}", params=request.query_params.multi_items()
                )
                status = result.status_code
                if status < 500:
                    upstream = result
                    node.completed += 1
                    break
            except httpx.TimeoutException:
                status = 504
            except httpx.HTTPError:
                status = 502
            finally:
                node.active -= 1
            node.failures += 1
            node.healthy = False

        elapsed = round((perf_counter() - start) * 1000)
        totals["success" if 200 <= status < 300 else "errors"] += 1
        events.appendleft({"route": " → ".join(attempts) or "No ready server",
                           "status": status, "ms": elapsed})
        logger.info("GET /proxy/%s attempts=%s status=%d duration_ms=%d", path, attempts, status, elapsed)
        if upstream is None:
            raise HTTPException(status, "No ready server" if not attempts else "Upstream failed")
        return Response(upstream.content, status_code=status,
                        headers={"X-Upstream": attempts[-1], "Cache-Control": "no-store",
                                 "Content-Type": upstream.headers.get("content-type", "application/json")})

    return app
