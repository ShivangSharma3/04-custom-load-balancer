"""Measure live distribution under the currently selected policy."""

import asyncio
from collections import Counter
from time import perf_counter

import httpx


async def run():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8003", trust_env=False) as client:
        initial = (await client.get("/api/stats")).raise_for_status().json()
        print(initial["policy"])
        counts = Counter()
        start = perf_counter()
        for _ in range(10):
            results = await asyncio.gather(*(client.get("/proxy/hello?delay_ms=30") for _ in range(12)))
            for result in results:
                result.raise_for_status()
                counts[result.headers["X-Upstream"]] += 1
        print(dict(counts), f"{perf_counter() - start:.3f}s")


if __name__ == "__main__":
    asyncio.run(run())
