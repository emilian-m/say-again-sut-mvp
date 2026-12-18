"""Run a WebSocket SUT with audio I/O and local LLM processing.

Accepts WAV audio input, processes through Whisper (STT) → Ollama (LLM) → Piper (TTS),
and returns generated audio response.
"""

import argparse
import asyncio
import json
import logging
from collections.abc import Mapping

from websockets.asyncio.server import serve

from sayagain_ws_sut.audio_pipeline import AudioPipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Global pipeline instance (models are lazy-loaded on first request)
pipeline = None


async def handle_client(websocket) -> None:
    """Handle a WebSocket client connection."""
    global pipeline
    client_addr = websocket.remote_address
    logger.info(f"Client connected: {client_addr}")
    if pipeline is not None:
        pipeline._history.clear()

    try:
        async for raw_message in websocket:
            try:
                message = json.loads(raw_message)
            except (json.JSONDecodeError, UnicodeDecodeError) as e:
                logger.warning(f"Invalid JSON from {client_addr}: {e}")
                await websocket.send(
                    json.dumps(
                        {"type": "error", "message": "Expected valid JSON."}
                    )
                )
                continue

            # Dispatch based on message type
            if not isinstance(message, Mapping):
                logger.warning(f"Non-mapping message from {client_addr}")
                await websocket.send(
                    json.dumps(
                        {"type": "error", "message": "Expected a JSON object."}
                    )
                )
                continue

            msg_type = message.get("type")

            if msg_type == "audio.input":
                if message.get("codec") != "opus":
                    await websocket.send(
                        json.dumps(
                            {
                                "type": "audio.error",
                                "message": "Expected Ogg Opus audio (codec: opus).",
                            }
                        )
                    )
                    continue
                # Initialize pipeline on first request
                if pipeline is None:
                    logger.info("Initializing audio pipeline...")
                    try:
                        pipeline = AudioPipeline()
                    except Exception as e:
                        logger.error(f"Failed to initialize pipeline: {e}")
                        await websocket.send(
                            json.dumps(
                                {
                                    "type": "error",
                                    "message": f"Pipeline initialization failed: {e}",
                                }
                            )
                        )
                        continue

                # Process audio
                audio_bytes = message.get("audio_bytes")
                if not audio_bytes:
                    logger.warning("No audio_bytes in message")
                    await websocket.send(
                        json.dumps(
                            {
                                "type": "error",
                                "message": "Missing audio_bytes field.",
                            }
                        )
                    )
                    continue

                logger.debug(f"Processing audio from {client_addr}")
                result = pipeline.process_audio(audio_bytes)

                if "error" in result:
                    logger.warning(f"Pipeline error: {result['error']}")
                    await websocket.send(
                        json.dumps(
                            {
                                "type": "audio.error",
                                "message": result["error"],
                                "transcription": result.get("transcription", ""),
                            }
                        )
                    )
                else:
                    logger.info(
                        "Client said (transcribed): %s", result["transcription"]
                    )
                    logger.info(
                        "SUT said: %s", result["response"]
                    )
                    await websocket.send(
                        json.dumps(
                            {
                                "type": "audio.output",
                                "codec": "opus",
                                "audio_bytes": result["audio_bytes"],
                                "transcription": result["transcription"],
                                "response": result["response"],
                                "sample_rate": result.get("sample_rate", 22050),
                            }
                        )
                    )
            else:
                logger.warning(f"Unknown message type from {client_addr}: {msg_type}")
                await websocket.send(
                    json.dumps(
                        {
                            "type": "error",
                            "message": f"Unknown message type: {msg_type}. "
                            "Expected: audio.input",
                        }
                    )
                )

    except Exception as e:
        logger.error(f"Error handling client {client_addr}: {e}")
    finally:
        logger.info(f"Client disconnected: {client_addr}")


async def serve_forever(host: str, port: int) -> None:
    """Run the WebSocket server indefinitely."""
    logger.info(f"Starting WebSocket server on {host}:{port}")
    logger.info("Waiting for audio input messages (type: 'audio.input')")
    async with serve(handle_client, host, port, max_size=16 * 1024 * 1024, ping_interval=None):
        logger.info("Server running. Press Ctrl+C to stop.")
        await asyncio.Future()


def main() -> None:
    """Parse arguments and start the server."""
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Server host (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8765,
        help="Server port (default: 8765)",
    )
    parser.add_argument(
        "--whisper-model",
        default="base",
        choices=["tiny", "base", "small", "medium", "large"],
        help="Whisper model size (default: base)",
    )
    parser.add_argument(
        "--ollama-model",
        default="qwen2.5:7b",
        help="Ollama model to use (default: qwen2.5:7b)",
    )
    parser.add_argument(
        "--ollama-host",
        default="http://localhost:11434",
        help="Ollama API endpoint (default: http://localhost:11434)",
    )
    parser.add_argument(
        "--piper-voice",
        default="de_DE-kerstin-medium.onnx",
        help="Piper voice .onnx path (default: de_DE-kerstin-medium.onnx)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level (default: INFO)",
    )

    args = parser.parse_args()

    # Set logging level
    logging.getLogger().setLevel(getattr(logging, args.log_level))

    logger.info("SayAgain WebSocket SUT with Audio/LLM")
    logger.info(f"Configuration:")
    logger.info(f"  Whisper model: {args.whisper_model}")
    logger.info(f"  Ollama model: {args.ollama_model}")
    logger.info(f"  Ollama host: {args.ollama_host}")
    logger.info(f"  Piper voice: {args.piper_voice}")

    global pipeline
    pipeline = AudioPipeline(
        whisper_model=args.whisper_model,
        ollama_model=args.ollama_model,
        ollama_host=args.ollama_host,
        piper_voice=args.piper_voice,
    )
    asyncio.run(serve_forever(args.host, args.port))


if __name__ == "__main__":
    main()

