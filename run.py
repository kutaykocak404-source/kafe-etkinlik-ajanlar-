"""Entrypoint for starting Atelier Workshop Studio locally."""

import os
from pathlib import Path
from dotenv import load_dotenv
import uvicorn

load_dotenv(Path(__file__).resolve().parent / ".env")

if __name__ == "__main__":
    host = os.getenv("ATELIER_HOST", "127.0.0.1")
    port = int(os.getenv("ATELIER_PORT", "8095"))
    uvicorn.run("app.main:app", host=host, port=port, reload=False)
