"""Run the API with an in-memory Redis. The cache is empty again after each restart."""

import os
import threading

import uvicorn
from fakeredis import TcpFakeServer


def start_redis(port: int) -> None:
    server = TcpFakeServer(("127.0.0.1", port), server_type="redis")
    server.daemon_threads = True  # so ctrl+c works
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ |= {"REDIS_URL": f"redis://127.0.0.1:{port}", "API_SECRET": ""}


if __name__ == "__main__":
    start_redis(5001)
    uvicorn.run("app.main:app", port=8000, reload=True, reload_dirs=["app"])
