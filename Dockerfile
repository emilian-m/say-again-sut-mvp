FROM python:3.11-slim@sha256:d53230baf257e695b3d3096b8bfe47bb24ebde171eb74b9d3c5164cf017849cf
COPY --from=ghcr.io/astral-sh/uv:0.12.13 /uv /usr/local/bin/uv
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libsndfile1 \
    && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock README.md LICENSE THIRD_PARTY_NOTICES.md ./
COPY LICENSES/ LICENSES/
COPY sayagain_ws_sut/ sayagain_ws_sut/
RUN uv lock --check && uv sync --frozen --no-dev --no-editable \
    && /app/.venv/bin/python -m piper_tts.download_voices --download-dir /app de_DE-kerstin-medium
ARG SOURCE_REVISION=unknown
ENV SOURCE_REVISION=$SOURCE_REVISION
ENV PATH=/app/.venv/bin:$PATH
ENTRYPOINT ["sayagain-ws-sut"]
CMD ["--host", "0.0.0.0", "--port", "8765", "--piper-voice", "/app/de_DE-kerstin-medium.onnx"]
