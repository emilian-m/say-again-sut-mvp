FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md LICENSE THIRD_PARTY_NOTICES.md ./
COPY LICENSES/ LICENSES/
COPY sayagain_ws_sut/ sayagain_ws_sut/
RUN pip install --no-cache-dir . \
    && python -m piper_tts.download_voices --download-dir /app de_DE-kerstin-medium

ENTRYPOINT ["sayagain-ws-sut"]
CMD ["--host", "0.0.0.0", "--port", "8765", "--piper-voice", "/app/de_DE-kerstin-medium.onnx"]
