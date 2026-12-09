import asyncio
from multiprocessing import get_context

import pytest
import uvicorn
from fastapi import FastAPI, WebSocket
from websockets.asyncio import client

app = FastAPI()


@app.websocket("/")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    async for data in websocket.iter_text():
        await websocket.send_text(f"You sent: {data}")


def run_uvicorn(port):
    uvicorn.run(app, port=port)


@pytest.mark.asyncio
async def test_uvicorn_ws_works_in_prod(free_tcp_port):
    proc = get_context("spawn").Process(target=run_uvicorn, args=(free_tcp_port,))
    proc.start()
    try:
        await asyncio.sleep(2)
        async with client.connect(f"ws://127.0.0.1:{free_tcp_port}") as ws:
            await ws.send("hohoho")
            message = await asyncio.wait_for(ws.recv(), timeout=5)
            assert message == "You sent: hohoho"
    finally:
        proc.terminate()
        proc.join(timeout=5)
        if proc.is_alive():
            proc.kill()
            proc.join()
