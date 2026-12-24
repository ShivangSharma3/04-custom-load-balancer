"""Start the local lab and stop its three upstream processes on exit."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

import uvicorn


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    workers = []
    try:
        for index, letter in enumerate("ABC"):
            workers.append(subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "load_balancer.demo:app",
                 "--port", str(8101 + index), "--log-level", "warning"],
                cwd=Path(__file__).parent, env={**os.environ, "SERVER_NAME": f"Node {letter}"},
            ))
        uvicorn.run("core.main:app", host=args.host, port=8003, proxy_headers=False)
    finally:
        for worker in workers:
            if worker.poll() is None:
                worker.terminate()
        for worker in workers:
            worker.wait()


if __name__ == "__main__":
    main()
