"""Convert between internal WAV audio and Ogg Opus transport audio."""

import subprocess


class AudioCodecError(RuntimeError):
    """Audio could not be converted to the required transport format."""


def wav_to_opus(audio: bytes) -> bytes:
    return _run_ffmpeg(
        audio,
        "WAV to Opus conversion",
        [
            "-f",
            "wav",
            "-i",
            "pipe:0",
            "-vn",
            "-c:a",
            "libopus",
            "-application",
            "voip",
            "-b:a",
            "24k",
            "-f",
            "ogg",
            "pipe:1",
        ],
    )


def opus_to_wav(audio: bytes) -> bytes:
    if not audio.startswith(b"OggS") or b"OpusHead" not in audio[:256]:
        raise AudioCodecError("Expected Ogg Opus audio.")
    return _run_ffmpeg(
        audio,
        "Opus to WAV conversion",
        [
            "-f",
            "ogg",
            "-i",
            "pipe:0",
            "-vn",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-f",
            "wav",
            "pipe:1",
        ],
    )


def _run_ffmpeg(audio: bytes, operation: str, arguments: list[str]) -> bytes:
    try:
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", *arguments],
            input=audio,
            capture_output=True,
            check=True,
            timeout=15,
        )
    except FileNotFoundError as error:
        raise AudioCodecError("FFmpeg is required for Opus transport.") from error
    except subprocess.CalledProcessError as error:
        detail = error.stderr.decode("utf-8", errors="replace").strip()
        raise AudioCodecError(f"{operation} failed: {detail}") from error
    if not result.stdout:
        raise AudioCodecError(f"{operation} produced no audio.")
    return result.stdout
