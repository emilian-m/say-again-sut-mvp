"""Real, offline synthesis against each provisioned voice."""

import hashlib
import io
import os
import unittest
import wave
from array import array
from pathlib import Path

from sayagain_ws_sut.audio_pipeline import AudioPipeline
from sayagain_ws_sut.provision_voice import CHECKSUMS


class SpeechTest(unittest.TestCase):
    def test_kristin(self):
        self.check_voice("en-US", "en_US-kristin-medium.onnx", "Good morning. How can I help you?")

    def test_kerstin(self):
        self.check_voice("de-DE", "de_DE-kerstin-medium.onnx", "Guten Morgen. Wie kann ich helfen?")

    def check_voice(self, locale, model, greeting):
        pipeline = AudioPipeline(locale=locale)
        self.assertEqual(pipeline.piper_voice, model)
        if not Path(model).exists() and os.getenv("REQUIRE_VOICE") != locale:
            self.skipTest(f"Provision {locale} before running the native smoke test")
        for name in (model, model + ".json"):
            with Path(name).open("rb") as source:
                self.assertEqual(hashlib.file_digest(source, "sha256").hexdigest(), CHECKSUMS[name])
        audio, rate = pipeline._text_to_speech(greeting)
        with wave.open(io.BytesIO(audio), "rb") as wav:
            self.assertEqual(rate, 22050)
            self.assertEqual(wav.getframerate(), rate)
            self.assertEqual(wav.getnchannels(), 1)
            self.assertEqual(wav.getsampwidth(), 2)
            self.assertGreater(wav.getnframes(), rate // 2)
            samples = array("h", wav.readframes(wav.getnframes()))
            self.assertGreater(max(map(abs, samples)), 100)
