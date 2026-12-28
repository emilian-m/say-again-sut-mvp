# Say-again receptionist

This repository provides the **system under test (SUT)** for the [Say-again voice evaluator](https://github.com/emilian-m/say-again-mvp). It simulates a doctor's receptionist in US English or German. It has no appointment database and receives no scenario file or expected answers.

## Run with the evaluator

For a complete call, follow the evaluator's [quick local setup](https://github.com/emilian-m/say-again-mvp#quick-local-setup). Its Compose project builds both repositories, starts shared Ollama and runs the caller and judge. See the [local runbook](https://github.com/emilian-m/say-again-mvp/blob/main/docs/local-runbook.md) for batch runs, model selection and troubleshooting.

**Compose defaults to English. Standalone builds default to German** for compatibility with existing clients.

| Locale | Piper receptionist | Whisper language |
|---|---|---|
| `en-US` | `en_US-kristin-medium.onnx` | `en` |
| `de-DE` | `de_DE-kerstin-medium.onnx` | `de` |

The locale selects the receptionist prompt, fallback replies, warmup and recognition language. The server uses `--locale` first, then `SUT_LOCALE`, then `de-DE`.

## Native server

For standalone development, install Python 3.11+, uv, FFmpeg with libopus and libsndfile. Start Ollama at `http://127.0.0.1:11434`. Run these commands from this repository's root. Initial setup and first use require network access for uncached dependencies and models.

```bash
export SUT_LOCALE=en-US  # Or de-DE
uv run --locked python -m sayagain_ws_sut.provision_voice "$SUT_LOCALE"
uv run --locked sayagain-ws-sut --locale "$SUT_LOCALE" --operation-timeout 180
```

The server listens on `ws://127.0.0.1:8765`. It defaults to `--ollama-model qwen2.5:7b` and `--whisper-model small`. A client can send `session.prepare` to warm the models and clear warmup history. A TCP probe checks liveness only.

Provisioning replaces the selected ONNX file and adjacent JSON in the working directory after verification. Use `--directory DIRECTORY` to install elsewhere and `--piper-voice PATH` to select the corresponding ONNX file. The running server reads local voice files only.

## Docker builds and voice verification

```bash
docker build -t sayagain-sut:de .
docker build --build-arg SUT_LOCALE=en-US -t sayagain-sut:en .
```

Each image contains one voice. The build synthesizes a greeting and checks for non-silent mono PCM at 22,050 Hz. Changing locale at runtime requires a matching local voice and sidecar.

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

## Protocol

The server accepts one active WebSocket session. Send one JSON message per complete audio turn.

```json
{"type":"audio.input","codec":"opus","audio_bytes":"<base64 Ogg Opus>"}
```

FFmpeg decodes the audio, Whisper recognizes the caller, Ollama generates the reply and Piper synthesizes it. The server returns `audio.output` with `audio_bytes`, `response`, `transcription`, `sample_rate`, `metadata` and diagnostics. Inspect `metadata.locale`, `metadata.language` and `metadata.piper_voice` on `session.ready` or `audio.output` to verify the effective configuration.

Malformed requests, pipeline failures and timeouts return `audio.error` with a fixed message and close code 1011. Error frames and close reasons omit internal exception details. A second connection receives a busy error and close code 1013. A reusable worker keeps models loaded and resets history between sessions. A disconnect during processing or a worker timeout triggers cleanup before another call starts. Restart the service if cleanup fails.

The evaluator judges the returned text and saves audio for inspection. The protocol supports complete turns only. It has no live telephone connection or interruption handling.

## Logging and privacy

The server omits recognized speech and receptionist replies from logs by
default, including at `--log-level DEBUG`. To log both at INFO for a
fictional test call, set `SAYAGAIN_LOG_TRANSCRIPTS=1` in the server process
or pass `-e SAYAGAIN_LOG_TRANSCRIPTS=1` to `docker run`. Only the exact value
`1` enables this. Unset it and restart the server to disable it. The
evaluator controls its own logs separately.

WebSocket replies still contain audio, transcripts and model diagnostics.
Use trusted clients and networks. Clients can retain that data in reports
and recordings. Restrict access to these files and container logs, review
them before sharing and delete them when no longer needed.

## Tests and release

```bash
uv run --locked --extra test python -m pytest
```

Native speech tests skip missing voice files. Docker builds require the selected voice. Code is GPL-3.0-or-later; see [third-party notices](THIRD_PARTY_NOTICES.md) for voice/model attribution.
