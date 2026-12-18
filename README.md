# SayAgain WebSocket Audio SUT

This repository provides a local WebSocket system under test for Say-Again:

```text
Input Opus -> faster-whisper STT -> Ollama reply -> Piper TTS -> Output Opus
```

It has no scenario access. It receives only WebSocket audio input and maintains
a short in-memory conversation history per evaluator connection.

## Recommended run mode

Start the complete stack from the **Say-Again prototype repository**, not from
this directory:

```bash
cd /absolute/path/to/say-again-prototype
export SUT_REPO_DIR=/absolute/path/to/sayagain-ws-sut
docker compose up -d --build sut
docker compose --profile evaluator up --build evaluator
```

That Compose project owns the `evaluator`, `sut`, and `ollama` containers and puts
them on one network. Repositories may be stored in unrelated filesystem
locations.

## Local server

To run the SUT without the full Compose stack:

```bash
uv sync
uv run sayagain-ws-sut \
  --host 127.0.0.1 \
  --port 8765 \
  --ollama-host http://127.0.0.1:11434 \
  --ollama-model qwen2.5:7b \
  --piper-voice /path/to/de_DE-kerstin-medium.onnx
```

Requirements are:

- Ollama running and reachable at `--ollama-host`;
- FFmpeg with `libopus` support for Ogg Opus conversion;
- a Piper voice `.onnx` file and its adjacent `.onnx.json`;
- network access on first use to download the Whisper model.

Default runtime values are `base` Whisper, `qwen2.5:7b`, German transcription,
and the female German Kerstin Piper voice. The Say-Again caller uses the male
Thorsten voice by default, so the two speakers are audibly distinct.

## WebSocket protocol

Input:

```json
{"type":"audio.input","codec":"opus","audio_bytes":"<base64 Ogg Opus>"}
```

Successful output:

```json
{
  "type": "audio.output",
  "codec": "opus",
  "audio_bytes": "<base64 Ogg Opus>",
  "transcription": "What Whisper heard",
  "response": "What Ollama generated",
  "sample_rate": 22050
}
```

Processing errors return:

```json
{"type":"audio.error","message":"Description","transcription":""}
```

The SUT converts Ogg Opus input to WAV for Whisper and converts Piper WAV
output back to Ogg Opus with FFmpeg.

## Resource controls

- Replies are limited to 64 generated tokens. The prompt instructs the SUT to
  request only missing task details, confirm a completed outcome in one
  sentence, and avoid generic follow-up questions or invented email actions.
- Conversation history retains at most four exchanges.
- The SUT is CPU-based by default.
- The evaluator owns the 300-second (5-minute) total conversation timeout.

## Logs and tests

From the prototype Compose project:

```bash
docker compose logs -f sut
docker compose logs -f ollama
```

Clean up the project stack from the prototype directory:

```bash
docker compose --profile evaluator down
```

Use `--volumes` to delete the shared Ollama/Whisper caches or `--rmi local` to
delete locally built images. See the prototype README's Docker cleanup section
before combining these destructive flags.

Run SUT tests with:

```bash
uv run --with pytest --with pytest-asyncio pytest
```

## License and attribution

This project's original code is licensed under GPL-3.0-or-later; see
[LICENSE](LICENSE). Dependencies, models, and voice data retain their own
licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the
release checklist and model attributions.

Audio and transcript content may be sensitive. The SUT logs transcribed input
and generated replies at INFO level; do not expose those logs publicly.
