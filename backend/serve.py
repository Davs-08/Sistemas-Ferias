from __future__ import annotations

import uvicorn


if __name__ == "__main__":
    uvicorn.run("main:app", host="192.168.20.123", port=8000)
