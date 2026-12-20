import asyncio
import json
import sys
import pytest
from websockets.asyncio.server import serve
from websockets.asyncio.client import connect
from sayagain_ws_sut.server import SingleCallServer
from sayagain_ws_sut.worker import PipelineWorker


class FakeWorker:
    def __init__(self):
        self.history = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.drained = asyncio.Event()

    async def request(self, payload):
        if payload["op"] == "reset":
            self.history.clear()
            return {}
        self.history.append("A")
        self.entered.set()
        try:
            await self.release.wait()
        except asyncio.CancelledError:
            await asyncio.sleep(0.03)
            self.drained.set()
            raise
        return {"response": "Done", "transcription": "A", "audio_bytes": "audio"}


def test_busy_connection_cannot_reset_history_and_disconnect_drains():
    async def run():
        worker = FakeWorker()
        service = SingleCallServer(worker)
        async with serve(service.handle, "127.0.0.1", 0) as listener:
            url = f"ws://127.0.0.1:{listener.sockets[0].getsockname()[1]}"
            a = await connect(url)
            await a.send(json.dumps({"type": "audio.input", "codec": "opus", "audio_bytes": "a"}))
            await worker.entered.wait()
            async with connect(url) as b:
                assert "busy" in json.loads(await b.recv())["message"]
            assert worker.history == ["A"]
            await a.close()
            await asyncio.wait_for(worker.drained.wait(), 1)
            for _ in range(20):
                if not service.busy:
                    break
                await asyncio.sleep(0.01)
            assert not service.busy
            async with connect(url):
                await asyncio.sleep(0.03)
                assert worker.history == []

    asyncio.run(run())


def test_stuck_real_worker_process_is_reaped():
    async def run():
        code = 'import json,sys,time;print(json.dumps({"ready":True}),flush=True);sys.stdin.readline();time.sleep(30)'
        worker = PipelineWorker({}, timeout=0.2, command=[sys.executable, "-c", code])
        with pytest.raises(TimeoutError):
            await worker.request({"op": "audio"})
        assert worker.process is None
        assert worker.failure is None

    asyncio.run(run())
