"""Audio processing pipeline: Whisper (STT) → Ollama (LLM) → Piper (TTS)."""

import base64
import io
import json
import logging
import re
import wave
import os
from pathlib import Path

import librosa
from faster_whisper import WhisperModel
from ollama import Client as OllamaClient
from piper_tts import PiperVoice

from sayagain_ws_sut.audio_codec import opus_to_wav, wav_to_opus

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Du bist ein Telefon-Assistent. Antworte auf Deutsch in höchstens zwei kurzen "
    "Sätzen. Frage nur nach Informationen, die für die laufende Aufgabe fehlen. "
    "Sobald alle Angaben bestätigt sind, bestätige das Ergebnis in genau einem "
    "abschließenden Satz. Dann keine weitere Frage, kein Angebot und keine Bitte "
    "um weitere Anliegen, Fragen, Anmerkungen oder E-Mails. Behaupte niemals, "
    "eine E-Mail oder andere Aktion außerhalb dieses Gesprächs durchgeführt zu haben. "
    "Gib ausschließlich eine kurze deutsche Gesprächsäußerung zurück. Keine "
    "Erklärungen, kein Code, keine Übersetzung und keine andere Sprache."
)
MAX_REPLY_TOKENS = 64
MAX_HISTORY_TURNS = 4
REPLY_FORMAT = {
    "type": "object",
    "properties": {"reply": {"type": "string"}},
    "required": ["reply"],
    "additionalProperties": False,
}
INVALID_REPLY_CHARS = re.compile(r"[\u2e80-\u9fff\uac00-\ud7af]")
SAFE_REPLY = "Entschuldigung, bitte wiederholen Sie Ihre Anfrage."


class AudioPipeline:
    """End-to-end audio processing: speech-to-text → LLM → text-to-speech."""

    def __init__(
        self,
        whisper_model: str = "small",
        ollama_model: str = "qwen2.5:7b",
        ollama_host: str = "http://localhost:11434",
        piper_voice: str = "de_DE-kerstin-medium.onnx",
        sample_rate: int = 16000,
    ):
        """Initialize the audio pipeline with configured models.

        Args:
            whisper_model: Whisper model size (tiny, base, small, medium, large)
            ollama_model: Ollama model name (e.g., mistral, llama2, neural-chat)
            ollama_host: Ollama API endpoint
            piper_voice: Piper voice/model identifier
            sample_rate: Default audio sample rate (Hz)
        """
        self.whisper_model = whisper_model
        self.ollama_model = ollama_model
        self.ollama_host = ollama_host
        self.piper_voice = piper_voice
        self.sample_rate = sample_rate

        self._whisper = None
        self._ollama = None
        self._piper = None
        self._history: list[dict[str, str]] = []
        self._model_digest = None
        self._last_model_response = None

    @property
    def whisper(self) -> WhisperModel:
        """Lazy-load Whisper model."""
        if self._whisper is None:
            logger.info(f"Loading Whisper {self.whisper_model} model...")
            self._whisper = WhisperModel(self.whisper_model, device="cpu", compute_type="float32")
        return self._whisper

    @property
    def ollama(self) -> OllamaClient:
        """Lazy-load Ollama client."""
        if self._ollama is None:
            logger.info(f"Connecting to Ollama at {self.ollama_host}...")
            self._ollama = OllamaClient(host=self.ollama_host, timeout=60)
            self._ensure_model_available()
        return self._ollama

    def _ensure_model_available(self) -> None:
        """Ensure the Ollama model is downloaded."""
        try:
            models_response = self.ollama.list()
            available_models = [m.model for m in models_response.models]
            self._model_digest = next(
                (m.digest for m in models_response.models if m.model == self.ollama_model), None
            )
            requested_model = (
                self.ollama_model if ":" in self.ollama_model else f"{self.ollama_model}:latest"
            )

            if requested_model not in available_models:
                logger.info(f"Pulling Ollama model: {self.ollama_model}...")
                self.ollama.pull(self.ollama_model)
                logger.info(f"Successfully pulled {self.ollama_model}")
        except Exception as e:
            logger.error(f"Failed to manage Ollama models: {e}")
            raise

    def _speech_to_text(self, audio_bytes: bytes, sample_rate: int = 16000) -> str:
        """Convert audio bytes to text using Whisper.

        Args:
            audio_bytes: WAV audio data
            sample_rate: Sample rate of the audio

        Returns:
            Transcribed text
        """
        try:
            # Load audio from bytes
            audio_data, _ = librosa.load(io.BytesIO(audio_bytes), sr=sample_rate, mono=True)

            # Run Whisper
            segments, info = self.whisper.transcribe(audio_data, language="de")
            text = "".join(segment.text for segment in segments).strip()

            if not text:
                logger.warning("Whisper returned empty transcription")
                text = ""
            else:
                logger.debug(f"Transcribed: {text}")

            return text
        except Exception as e:
            logger.error(f"Speech-to-text failed: {e}")
            raise

    def _generate_response(self, text: str) -> str:
        """Reply via Ollama using a short rolling history."""
        self._history.append({"role": "user", "content": text})
        self._history = self._history[-2 * MAX_HISTORY_TURNS :]
        resp = self.ollama.chat(
            model=self.ollama_model,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, *self._history],
            format=REPLY_FORMAT,
            options={"num_predict": MAX_REPLY_TOKENS, "temperature": 0.3},
        )
        self._last_model_response = {
            "content": resp["message"]["content"],
            "done_reason": getattr(resp, "done_reason", None),
        }
        answer = self._parse_reply(resp["message"]["content"])
        self._history.append({"role": "assistant", "content": answer})
        return answer

    @staticmethod
    def _parse_reply(content: str) -> str:
        try:
            parsed = json.loads(content)
            answer = parsed.get("reply")
        except (json.JSONDecodeError, AttributeError):
            logger.warning("Ollama returned invalid structured reply JSON.")
            return SAFE_REPLY
        if (
            not isinstance(answer, str)
            or not answer.strip()
            or len(answer) > 500
            or INVALID_REPLY_CHARS.search(answer)
            or "```" in answer
            or "def " in answer.casefold()
            or "dataframe" in answer.casefold()
        ):
            logger.warning("Ollama returned non-dialogue reply; using safe fallback.")
            return SAFE_REPLY
        return " ".join(answer.split())

    def _text_to_speech(self, text: str) -> tuple[bytes, int]:
        """Synthesize WAV audio with a local Piper voice."""
        if self._piper is None:
            self._piper = PiperVoice.load(self.piper_voice)
        out = io.BytesIO()
        with wave.open(out, "wb") as wav:
            self._piper.synthesize_wav(text, wav)
        audio = out.getvalue()
        return audio, self._piper.config.sample_rate

    def process_audio(self, audio_bytes_base64: str) -> dict:
        """Process audio through the full pipeline.

        Args:
            audio_bytes_base64: Base64-encoded WAV audio data

        Returns:
            Dictionary with:
                - audio_bytes: Base64-encoded response audio
                - transcription: What the user said
                - response: What the LLM generated
                - sample_rate: Output audio sample rate
        """
        try:
            # Decode input audio
            audio_bytes = opus_to_wav(base64.b64decode(audio_bytes_base64, validate=True))
            logger.debug(f"Received {len(audio_bytes)} bytes of audio")

            # Stage 1: Speech to Text
            user_text = self._speech_to_text(audio_bytes, self.sample_rate)
            if not user_text:
                return {
                    "error": "Could not transcribe audio",
                    "transcription": "",
                    "response": "",
                }

            # Stage 2: LLM Response
            bot_response = self._generate_response(user_text)

            # Stage 3: Text to Speech
            response_audio_bytes, output_sample_rate = self._text_to_speech(bot_response)

            # Encode response audio as base64
            response_audio_base64 = base64.b64encode(wav_to_opus(response_audio_bytes)).decode(
                "utf-8"
            )

            return {
                "audio_bytes": response_audio_base64,
                "transcription": user_text,
                "response": bot_response,
                "sample_rate": output_sample_rate,
                "diagnostics": {"model_response": self._last_model_response},
            }
        except Exception as e:
            logger.error(f"Pipeline processing failed: {e}")
            return {
                "error": str(e),
                "transcription": "",
                "response": "",
            }

    def metadata(self):
        return {
            "ollama_model": self.ollama_model,
            "model_digest": self._model_digest,
            "whisper_model": self.whisper_model,
            "compute_type": "float32",
            "language": "de",
            "piper_voice": Path(self.piper_voice).name,
            "sample_rate": self.sample_rate,
            "source_revision": os.environ.get("SOURCE_REVISION", "unknown"),
        }

    def prepare(self):
        audio, _ = self._text_to_speech("Bereit.")
        encoded = wav_to_opus(audio)
        decoded = opus_to_wav(encoded)
        self._speech_to_text(decoded)
        self.ollama.generate(model=self.ollama_model, prompt="", keep_alive="5m")
        self._history.clear()
