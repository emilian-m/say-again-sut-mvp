"""One active call; blocking inference lives in a reusable, terminable process."""

import argparse
import asyncio
import json
import logging
import math
import os
from contextlib import suppress

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed
from sayagain_ws_sut.locales import DEFAULT_LOCALE, LOCALES, resolve_voice
from sayagain_ws_sut.worker import PipelineWorker

logger = logging.getLogger(__name__)


def _parse_request(raw):
    message = json.loads(raw)
    if isinstance(message, dict):
        if message.get("type") == "session.prepare":
            return {"op": "prepare"}
        audio = message.get("audio_bytes")
        if (
            message.get("type") == "audio.input"
            and message.get("codec") == "opus"
            and isinstance(audio, str)
            and audio
        ):
            return {"op": "audio", "audio_bytes": audio}
    raise ValueError("Invalid request")


async def _send_error(websocket, message):
    # The peer may disconnect while the worker is failing.
    with suppress(ConnectionClosed):
        await websocket.send(json.dumps({"type": "audio.error", "message": message}))
        await websocket.close(code=1011, reason=message)


class SingleCallServer:
    def __init__(self, worker):
        self.worker = worker
        self.log_transcripts = os.getenv("SAYAGAIN_LOG_TRANSCRIPTS") == "1"
        self.busy = False

    async def process(self, websocket, payload):
        job = asyncio.create_task(self.worker.request(payload))
        closed = asyncio.create_task(websocket.wait_closed())
        try:
            done, _ = await asyncio.wait({job, closed}, return_when=asyncio.FIRST_COMPLETED)
            if closed in done:
                job.cancel()
                await asyncio.gather(job, return_exceptions=True)
                return None
            return await job
        finally:
            for task in (job, closed):
                if not task.done():
                    task.cancel()
            await asyncio.gather(job, closed, return_exceptions=True)

    async def handle(self, websocket):
        if self.busy:
            await websocket.send(
                json.dumps(
                    {"type": "audio.error", "message": "SUT busy: one active call is supported"}
                )
            )
            await websocket.close(code=1013, reason="SUT busy")
            return
        # No await between testing and acquiring the reservation.
        self.busy = True
        try:
            reset = await self.worker.request({"op": "reset"})
            if "error" in reset:
                raise RuntimeError("Worker reset failed")
            async for raw in websocket:
                try:
                    request = _parse_request(raw)
                except (ValueError, RecursionError):
                    await _send_error(websocket, "Invalid WebSocket request")
                    break
                result = await self.process(websocket, request)
                if result is None:
                    break
                if "error" in result:
                    raise RuntimeError("Worker operation failed")
                if request["op"] == "prepare":
                    await websocket.send(json.dumps({"type": "session.ready", **result}))
                    continue
                if self.log_transcripts:
                    logger.info("Client said (transcribed): %r", result.get("transcription"))
                    logger.info("SUT said: %r", result.get("response"))
                await websocket.send(
                    json.dumps({"type": "audio.output", "codec": "opus", **result})
                )
        except ConnectionClosed:
            return
        except Exception as error:
            logger.error("SUT session failed (%s)", type(error).__name__)
            # Never forward worker exceptions, request contents or diagnostic payloads.
            message = (
                "Pipeline deadline exceeded" if isinstance(error, TimeoutError)
                else "Pipeline failure"
            )
            await _send_error(websocket, message)
        finally:
            self.busy = False


async def serve_forever(host, port, worker):
    server = SingleCallServer(worker)
    try:
        async with serve(
            server.handle,
            host,
            port,
            max_size=16 * 1024 * 1024,
            ping_interval=None,
            close_timeout=2,
        ):
            logger.info("SUT listening on %s:%s; single-call mode", host, port)
            await asyncio.Future()
    finally:
        await worker.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--ollama-host", default="http://127.0.0.1:11434")
    parser.add_argument("--ollama-model", default="qwen2.5:7b")
    parser.add_argument(
        "--whisper-model", default="small", choices=["tiny", "base", "small", "medium", "large"]
    )
    parser.add_argument("--locale", choices=LOCALES, default=os.getenv("SUT_LOCALE", DEFAULT_LOCALE))
    parser.add_argument("--piper-voice", help="Override the locale-specific Piper ONNX path")
    parser.add_argument("--operation-timeout", type=float, default=120)
    parser.add_argument(
        "--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"]
    )
    args = parser.parse_args()
    if not math.isfinite(args.operation_timeout) or args.operation_timeout <= 0:
        parser.error("operation-timeout must be finite and positive")
    # WebSocket DEBUG records include headers and full conversation frames.
    handler = logging.StreamHandler()
    handler.addFilter(logging.Filter("sayagain_ws_sut"))
    logging.basicConfig(
        handlers=[handler],
        level=getattr(logging, args.log_level), format="%(asctime)s %(levelname)s %(message)s"
    )
    try:
        args.piper_voice = resolve_voice(args.locale, args.piper_voice)
    except ValueError as exc:
        parser.error(str(exc))
    config = {
        k: getattr(args, k)
        for k in ["locale", "ollama_host", "ollama_model", "whisper_model", "piper_voice"]
    }
    asyncio.run(serve_forever(args.host, args.port, PipelineWorker(config, args.operation_timeout)))


if __name__ == "__main__":
    main()
