# Say-Again single-call audio SUT

A local mock voice assistant for the companion Say-Again evaluator:

```text
Ogg Opus → FFmpeg → Whisper small (CPU float32) → Ollama → Piper → Ogg Opus
```

The server accepts **one active WebSocket session**. A second connection receives `audio.error`/close 1013 and cannot reset active history. The parent event loop remains responsive while a reusable child process owns blocking STT/LLM/TTS work. A disconnected or timed-out call kills and reaps the worker process group before a new session is accepted. A cleanup failure requires service restart. Normal sequential calls reuse models and reset history.

## Run with the evaluator

Use the evaluator's [local runbook](https://github.com/emilian-m/say-again-mvp/blob/codex/reliable-local-evaluation/docs/local-runbook.md). Its Compose project builds this repository, starts shared Ollama, explicitly prepares models, and runs an individual scenario or a serial batch. Set `SUT_REPO_DIR` if checkouts are not siblings.

The SUT never reads scenarios or expected appointment facts. It is a conversational mock with no appointment store or calendar tools.

## Native server

```bash
uv sync --locked
uv run --locked sayagain-ws-sut \
  --host 127.0.0.1 --port 8765 \
  --ollama-host http://127.0.0.1:11434 --ollama-model qwen2.5:7b \
  --whisper-model small --piper-voice /path/to/de_DE-kerstin-medium.onnx \
  --operation-timeout 180
```

Provide FFmpeg/libopus, Ollama/model, and the Piper voice plus adjacent JSON. The explicit `session.prepare` request warms the actual speech/model paths and clears warmup history; a TCP socket probe is liveness only. Whisper/voice/model downloads require network on first preparation. Readiness polling never runs repeated model generation.

## Protocol

Send `audio.input` with `codec: opus` and base64 Ogg Opus `audio_bytes`. A successful `audio.output` contains output audio, recognized caller `transcription`, generated `response`, sample rate, actual runtime `metadata`, and model diagnostics. Send `session.prepare` to receive `session.ready` after real preparation. Malformed input and processing errors return `audio.error`; pipeline failures close the session.

No streaming, interruptions, Twilio Media Streams, or real appointment operations are implemented. The evaluator's separate judgment is based on response text; saved audio remains important diagnostic evidence.

## Tests and release

```bash
uv lock --check
uv sync --locked --extra test
uv run --locked --extra test python -m pytest
```

Tests include busy-connection history protection, disconnect draining and actual worker-process timeout cleanup. Docker checks lock freshness before frozen installation. Code is GPL-3.0-or-later; see [third-party notices](THIRD_PARTY_NOTICES.md) for voice/model attribution. Logs and returned diagnostics include fictional conversation/model content; use an appropriate local output location for other data.
