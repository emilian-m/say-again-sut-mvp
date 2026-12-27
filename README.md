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

Provide FFmpeg/libopus, Ollama/model, and the Piper voice plus adjacent JSON. The explicit `session.prepare` request warms the actual speech/model paths and clears warmup history; a TCP socket probe is liveness only. Uncached Whisper and Ollama models require network access. Piper reads local files only. Readiness polling never runs repeated model generation.

## Locale selection

Choose one locale per Docker build. The image contains only the selected
ONNX model and JSON configuration. German remains the default.

```bash
docker build -t sayagain-sut:de .
docker build --build-arg SUT_LOCALE=en-US -t sayagain-sut:en .
```

| Build argument / native locale | Piper model | Whisper |
|---|---|---|
| `de-DE` | `de_DE-kerstin-medium.onnx` | `de` |
| `en-US` | `en_US-kristin-medium.onnx` | `en` |

The server uses `--locale` when supplied, then the image's `SUT_LOCALE`,
then `de-DE`. Switching at runtime requires supplying the matching local
voice and adjacent JSON via `--piper-voice`. No runtime voice downloads occur.

Both builds use the [pinned Piper revision](https://huggingface.co/rhasspy/piper-voices/tree/6992629d6fdfcf57cbf19cae34e747a532a390f6).
The installer verifies SHA-256 for both files before installing either.
Model digests were checked against the Git LFS pointers and repository tree.
For each JSON sidecar, the raw bytes were checked against the pinned tree's
Git blob ID before computing SHA-256 independently of the installer.

| Sidecar | Git blob ID |
|---|---|
| Kristin | `e94be84ab0dc3532b4b2b48cbb1f5d4a8746bedd` |
| Kerstin | `47d6f0378ba971569aea7e1f8c3d5af651589640` |

Voice overrides must match the selected locale in the Piper filename prefix
and the adjacent JSON's `language.code` when present. Custom filenames without
a locale prefix require the JSON file at startup.
See [voice credits and unresolved German weight rights](THIRD_PARTY_NOTICES.md).

Each build synthesizes a greeting with real Piper and checks for
non-silent mono PCM at 22,050 Hz. To run it natively from the repository root
after installing dependencies, use

```bash
uv run --locked python -m sayagain_ws_sut.provision_voice en-US
uv run --locked python -m unittest discover -s tests -p test_speech.py
uv run --locked sayagain-ws-sut --locale en-US
```

Native tests skip absent models. Docker requires the selected model.
The installer replaces the selected model and sidecar in the working directory
after verification. Use `--directory` to choose another destination.

The locale selects the receptionist prompt, fallback, warmup and Whisper
language. Inspect `metadata.locale` (`de-DE` or `en-US`), `metadata.language`
(`de` or `en`) and `metadata.piper_voice` (effective filename) in
`session.ready` and `audio.output`.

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
