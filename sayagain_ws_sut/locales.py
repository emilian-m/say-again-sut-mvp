"""Conversation and speech settings for each server locale."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_LOCALE = "de-DE"

GERMAN_PROMPT = (
    "Du bist ein Telefon-Assistent. Antworte auf Deutsch in höchstens zwei kurzen "
    "Sätzen. Frage nur nach Informationen, die für die laufende Aufgabe fehlen. "
    "Sobald alle Angaben bestätigt sind, bestätige das Ergebnis in genau einem "
    "abschließenden Satz. Dann keine weitere Frage, kein Angebot und keine Bitte "
    "um weitere Anliegen, Fragen, Anmerkungen oder E-Mails. Behaupte niemals, "
    "eine E-Mail oder andere Aktion außerhalb dieses Gesprächs durchgeführt zu haben. "
    "Gib ausschließlich eine kurze deutsche Gesprächsäußerung zurück. Keine "
    "Erklärungen, kein Code, keine Übersetzung und keine andere Sprache."
)

ENGLISH_PROMPT = (
    "You are a telephone receptionist. Respond in US English in at most two short "
    "sentences. Ask only for information missing from the current task. Once all "
    "details are confirmed, confirm the result in exactly one final sentence. "
    "Ask no further questions and make no offers or requests for additional "
    "concerns, questions, comments or emails. Never claim to have sent an email "
    "or taken any action outside this conversation. Return only a short spoken "
    "reply in English. No explanations, code, translations or other languages."
)


@dataclass(frozen=True)
class LocaleConfig:
    language: str
    prompt: str
    fallback: str
    warmup: str
    default_voice: str


LOCALES = {
    "de-DE": LocaleConfig(
        language="de",
        prompt=GERMAN_PROMPT,
        fallback="Entschuldigung, bitte wiederholen Sie Ihre Anfrage.",
        warmup="Bereit.",
        default_voice="de_DE-kerstin-medium.onnx",
    ),
    "en-US": LocaleConfig(
        language="en",
        prompt=ENGLISH_PROMPT,
        fallback="Sorry, could you please repeat your request?",
        warmup="Ready.",
        default_voice="en_US-kristin-medium.onnx",
    ),
}


def resolve_voice(locale: str, voice: str | None) -> str:
    if locale not in LOCALES:
        raise ValueError(f"Unsupported locale: {locale}")
    if voice is None:
        voice = LOCALES[locale].default_voice
    if not voice.strip():
        raise ValueError(f"Empty Piper voice for {locale}")
    prefix = re.match(r"^([a-z]{2,3}[_-][A-Z]{2})(?:[-.]|$)", Path(voice).name, re.I)
    if prefix and prefix[1].replace("_", "-").lower() != locale.lower():
        raise ValueError(f"Voice filename {voice} conflicts with {locale}")

    sidecar = Path(f"{voice}.json")
    if sidecar.exists():
        try:
            code = json.loads(sidecar.read_text(encoding="utf-8"))["language"]["code"]
        except (KeyError, TypeError, OSError, ValueError) as exc:
            raise ValueError(f"Invalid Piper language metadata in {sidecar}") from exc
        if not isinstance(code, str) or code.replace("_", "-").lower() != locale.lower():
            raise ValueError(f"Piper language {code!r} conflicts with {locale}")
    elif not prefix:
        raise ValueError(f"Cannot verify voice locale without {sidecar}")
    return voice
