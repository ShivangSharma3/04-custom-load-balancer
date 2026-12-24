"""Independent HTTP upstream used by the local lab."""
import asyncio
import os

from fastapi import FastAPI, Query

app = FastAPI()
name = os.getenv("SERVER_NAME", "demo")


@app.get("/health")
async def health():
    return {"server": name, "healthy": True}


@app.get("/hello")
async def hello(delay_ms: int = Query(100, ge=0, le=5000)):
    await asyncio.sleep(delay_ms / 1000)
    return {"server": name, "message": f"Hello from {name}", "delay_ms": delay_ms}
