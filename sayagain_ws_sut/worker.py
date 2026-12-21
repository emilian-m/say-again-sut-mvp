"""One reusable pipeline child. Killing its process group also stops codec children."""

import asyncio
import json
import os
import signal
import sys


class PipelineWorker:
    def __init__(self, configuration: dict, timeout: float = 120, command: list[str] | None = None):
        self.configuration = configuration
        self.timeout = timeout
        self.command = command or [
            sys.executable,
            "-m",
            "sayagain_ws_sut.worker",
            json.dumps(configuration),
        ]
        self.process = None
        self.lock = asyncio.Lock()
        self.failure = None

    async def close(self):
        process = self.process
        if process is None:
            return
        if process.returncode is None:
            try:
                if os.name == "posix":
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
            except ProcessLookupError:
                pass
        try:
            await asyncio.wait_for(process.wait(), 5)
        except BaseException:
            self.failure = "Pipeline cleanup failed; restart the SUT before admitting another call"
            raise
        self.process = None

    async def request(self, payload: dict):
        async with self.lock:
            if self.failure:
                raise RuntimeError(self.failure)
            try:
                async with asyncio.timeout(self.timeout):
                    if self.process is None:
                        self.process = await asyncio.create_subprocess_exec(
                            *self.command,
                            stdin=asyncio.subprocess.PIPE,
                            stdout=asyncio.subprocess.PIPE,
                            limit=24 * 1024 * 1024,
                            start_new_session=os.name == "posix",
                        )
                        ready = await self.process.stdout.readline()
                        if not ready or not json.loads(ready).get("ready"):
                            raise RuntimeError("Pipeline worker did not become ready")
                    self.process.stdin.write(json.dumps(payload).encode() + b"\n")
                    await self.process.stdin.drain()
                    reply = await self.process.stdout.readline()
                    if not reply:
                        raise RuntimeError("Pipeline worker exited unexpectedly")
                    return json.loads(reply)
            except BaseException:
                # Reservation cannot be released until old inference and its children are reaped.
                await self.close()
                raise


def main():
    from sayagain_ws_sut.audio_pipeline import AudioPipeline

    pipeline = AudioPipeline(**json.loads(sys.argv[1]))
    print(json.dumps({"ready": True}), flush=True)
    for line in sys.stdin:
        try:
            request = json.loads(line)
            if request["op"] == "reset":
                pipeline._history.clear()
                result = {"reset": True, "metadata": pipeline.metadata()}
            elif request["op"] == "prepare":
                pipeline.prepare()
                result = {"prepared": True, "metadata": pipeline.metadata()}
            elif request["op"] == "audio":
                result = pipeline.process_audio(request["audio_bytes"])
                result["metadata"] = pipeline.metadata()
            else:
                result = {"error": "Unknown worker operation"}
        except Exception as error:
            result = {"error": str(error)}
        print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
