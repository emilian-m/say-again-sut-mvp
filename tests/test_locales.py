"""Offline speech and dialogue regressions for both locales."""

import io
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from sayagain_ws_sut import audio_pipeline, server, worker
from sayagain_ws_sut.audio_pipeline import AudioPipeline


@pytest.mark.parametrize(
    "locale, language, voice, warmup, instruction, fallback, reply",
    [
        (
            "de-DE", "de", "de_DE-kerstin-medium.onnx", "Bereit.",
            "Antworte auf Deutsch", "Entschuldigung, bitte wiederholen Sie Ihre Anfrage.",
            "Wann passt es Ihnen?",
        ),
        (
            "en-US", "en", "en_US-kristin-medium.onnx", "Ready.",
            "Respond in US English", "Sorry, could you please repeat your request?",
            "What time works for you?",
        ),
    ],
)
def test_locale_pipeline(locale, language, voice, warmup, instruction, fallback, reply):
    pipeline = AudioPipeline() if locale == "de-DE" else AudioPipeline(locale=locale)
    pipeline._whisper = MagicMock()
    pipeline._whisper.transcribe.return_value = ([MagicMock(text=reply)], None)
    pipeline._ollama = MagicMock()
    pipeline._history.append({"role": "user", "content": "old"})

    def synthesize(text, wav):
        wav.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(20))

    with (
        patch.object(audio_pipeline.PiperVoice, "load") as load,
        patch.object(audio_pipeline.librosa, "load", return_value=("samples", 16000)),
        patch.object(audio_pipeline, "wav_to_opus", return_value=b"opus"),
        patch.object(audio_pipeline, "opus_to_wav", return_value=b"wav"),
    ):
        load.return_value.synthesize_wav.side_effect = synthesize
        pipeline.prepare()
        load.assert_called_once_with(voice)
        assert load.return_value.synthesize_wav.call_args.args[0] == warmup
        assert not pipeline._history
        pipeline._ollama.chat.return_value = {"message": {"content": "invalid"}}
        result = pipeline.process_audio("YQ==")
        assert result["transcription"] == reply
        assert result["response"] == fallback
        assert load.return_value.synthesize_wav.call_args.args[0] == fallback
        pipeline._whisper.transcribe.assert_called_with("samples", language=language)
        messages = pipeline._ollama.chat.call_args.kwargs["messages"]
        assert instruction in messages[0]["content"]
        assert pipeline._history[-1]["content"] == fallback

    assert pipeline._parse_reply('{"reply":"```"}') == fallback
    assert pipeline._parse_reply('{"reply":"' + reply + '"}') == reply
    metadata = pipeline.metadata()
    assert metadata["locale"] == locale
    assert metadata["language"] == language
    assert metadata["piper_voice"] == Path(voice).name


@pytest.mark.parametrize("locale", ["en-GB", "fr-FR"])
def test_unknown_locale(monkeypatch, locale):
    with pytest.raises(ValueError):
        AudioPipeline(locale=locale)
    monkeypatch.setattr("sys.argv", ["sut", "--locale", locale])
    with pytest.raises(SystemExit) as exc:
        server.main()
    assert exc.value.code == 2


def test_docker_locale_default(monkeypatch):
    monkeypatch.setenv("SUT_LOCALE", "en-US")
    monkeypatch.setattr("sys.argv", ["sut"])
    with patch.object(server, "PipelineWorker") as worker, patch.object(server, "serve_forever"):
        server.main()
    config = worker.call_args.args[0]
    assert config["locale"] == "en-US"
    assert config["piper_voice"] == "en_US-kristin-medium.onnx"


@pytest.mark.parametrize(
    "locale, wrong_voice",
    [
        ("en-US", "de_DE-kerstin-medium.onnx"),
        ("de-DE", "en_US-kristin-medium.onnx"),
        ("en-US", "en_GB-custom-medium.onnx"),
    ],
)
def test_incompatible_voice_rejected_before_worker(monkeypatch, locale, wrong_voice):
    with pytest.raises(ValueError, match="conflicts"):
        AudioPipeline(locale=locale, piper_voice=wrong_voice)
    monkeypatch.setattr("sys.argv", ["sut", "--locale", locale, "--piper-voice", wrong_voice])
    with patch.object(server, "PipelineWorker") as worker, pytest.raises(SystemExit) as exc:
        server.main()
    assert exc.value.code == 2
    worker.assert_not_called()


@pytest.mark.parametrize("locale, code", [("en-US", "en_US"), ("de-DE", "de_DE")])
def test_custom_voice_requires_matching_metadata(tmp_path, locale, code):
    voice = str(tmp_path / "custom.onnx")
    sidecar = Path(voice + ".json")
    for invalid in (None, "{}", "bad json", '{"language":{"code":"fr_FR"}}'):
        if invalid is not None:
            sidecar.write_text(invalid)
        with pytest.raises(ValueError):
            AudioPipeline(locale=locale, piper_voice=voice)
    sidecar.write_text('{"language":{"code":"' + code + '"}}')
    assert AudioPipeline(locale=locale, piper_voice=voice).piper_voice == voice


@pytest.mark.parametrize(
    "locale, language, voice",
    [("de-DE", "de", "de_DE-kerstin-medium.onnx"), ("en-US", "en", "en_US-kristin-medium.onnx")],
)
def test_worker_reports_locale_across_session(monkeypatch, capsys, locale, language, voice):
    config = {} if locale == "de-DE" else {"locale": locale}
    monkeypatch.setattr("sys.argv", ["worker", json.dumps(config)])
    requests = [{"op": "reset"}, {"op": "prepare"}, {"op": "audio", "audio_bytes": "YQ=="}]
    monkeypatch.setattr("sys.stdin", io.StringIO("".join(json.dumps(r) + "\n" for r in requests)))
    with (
        patch.object(AudioPipeline, "prepare", return_value=None),
        patch.object(AudioPipeline, "process_audio", return_value={"response": "OK"}),
    ):
        worker.main()
    ready, reset, prepared, audio = map(json.loads, capsys.readouterr().out.splitlines())
    assert ready["ready"] and reset["reset"] and prepared["prepared"] and audio["response"] == "OK"
    for result in (reset, prepared, audio):
        metadata = result["metadata"]
        assert metadata["locale"] == locale
        assert metadata["language"] == language
        assert metadata["piper_voice"] == voice
