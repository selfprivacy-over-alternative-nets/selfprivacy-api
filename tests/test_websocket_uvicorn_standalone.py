import asyncio
import time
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
        # Wait until the server listens instead of a fixed 2 s: started with "spawn", it imports
        # FastAPI + uvicorn anew, which took 2.24 s in the test VM on a slower machine.
        deadline = time.monotonic() + 30
        while True:
            try:
                ws_cm = client.connect(f"ws://127.0.0.1:{free_tcp_port}")
                await ws_cm.__aenter__()
                break
            except OSError:
                assert proc.is_alive(), f"the server process ended: {proc.exitcode}"
                assert (
                    time.monotonic() < deadline
                ), "the server did not listen within 30 s"
                await asyncio.sleep(0.2)
        async with ws_cm as ws:
            await ws.send("hohoho")
            message = await asyncio.wait_for(ws.recv(), timeout=5)
            assert message == "You sent: hohoho"
    finally:
        proc.terminate()
        proc.join(timeout=5)
        if proc.is_alive():
            proc.kill()
            proc.join()
