import asyncio
import json
import sys
from unittest.mock import AsyncMock, MagicMock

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


@pytest.mark.parametrize("setting", [None, "", "0", "true", "1"])
def test_transcripts_require_explicit_opt_in(monkeypatch, caplog, setting):
    monkeypatch.delenv("SAYAGAIN_LOG_TRANSCRIPTS", raising=False)
    if setting is not None:
        monkeypatch.setenv("SAYAGAIN_LOG_TRANSCRIPTS", setting)
    caplog.set_level("DEBUG", logger="sayagain_ws_sut")
    worker = MagicMock()
    reply = {"response": "private reply", "transcription": "private caller"}
    worker.request = AsyncMock(side_effect=[{}, reply])
    socket = MagicMock()
    socket.__aiter__.return_value = [
        json.dumps({"type": "audio.input", "codec": "opus", "audio_bytes": "audio"})
    ]
    socket.wait_closed = asyncio.Event().wait
    socket.send = AsyncMock()
    asyncio.run(SingleCallServer(worker).handle(socket))
    assert json.loads(socket.send.await_args.args[0])["response"] == "private reply"
    for text in reply.values():
        assert (text in caplog.text) == (setting == "1")


@pytest.mark.parametrize(
    "stage, failure, expected",
    [
        ("reset", RuntimeError("private reply"), "Pipeline failure"),
        ("reset", {"error": "private reply"}, "Pipeline failure"),
        ("prepare", {"error": "private reply"}, "Pipeline failure"),
        ("audio", {"error": "private reply", "response": "private reply"}, "Pipeline failure"),
        ("audio", ValueError("private reply"), "Pipeline failure"),
        ("audio", OSError("private reply"), "Pipeline failure"),
        ("audio", TimeoutError("private reply"), "Pipeline deadline exceeded"),
        ("malformed", None, "Invalid WebSocket request"),
    ],
)
def test_websocket_errors_hide_internal_details(stage, failure, expected, caplog, monkeypatch):
    monkeypatch.setenv("SAYAGAIN_LOG_TRANSCRIPTS", "1")
    caplog.set_level("DEBUG", logger="sayagain_ws_sut")
    worker = AsyncMock()
    worker.request.side_effect = [failure] if stage == "reset" else [{}, failure]
    socket = MagicMock()
    socket.send = AsyncMock()
    socket.close = AsyncMock()
    socket.wait_closed = asyncio.Event().wait
    messages = {
        "prepare": '{"type":"session.prepare"}',
        "malformed": "private reply",
        "audio": '{"type":"audio.input","codec":"opus","audio_bytes":"private reply"}',
    }
    socket.__aiter__.return_value = [messages.get(stage, "")]
    server = SingleCallServer(worker)
    asyncio.run(server.handle(socket))
    socket.send.assert_awaited_once()
    assert json.loads(socket.send.await_args.args[0]) == {"type": "audio.error", "message": expected}
    socket.close.assert_awaited_once_with(code=1011, reason=expected)
    assert "private reply" not in caplog.text
    assert not server.busy
