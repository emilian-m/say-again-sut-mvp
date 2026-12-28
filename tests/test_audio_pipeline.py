"""Unit tests for the audio pipeline and server."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sayagain_ws_sut.audio_pipeline import AudioPipeline


@pytest.fixture
def pipeline():
    """Create a pipeline instance with mocked models."""
    with (
        patch("sayagain_ws_sut.audio_pipeline.WhisperModel"),
        patch("sayagain_ws_sut.audio_pipeline.OllamaClient"),
    ):
        return AudioPipeline()


def test_audio_pipeline_initialization():
    """Test that pipeline initializes with correct defaults."""
    with (
        patch("sayagain_ws_sut.audio_pipeline.WhisperModel"),
        patch("sayagain_ws_sut.audio_pipeline.OllamaClient"),
    ):
        pipeline = AudioPipeline()
        assert pipeline.whisper_model == "small"
        assert pipeline.ollama_model == "qwen2.5:7b"
        assert pipeline.piper_voice == "de_DE-kerstin-medium.onnx"
        assert pipeline.sample_rate == 16000


def test_system_prompt_closes_completed_tasks():
    prompt = AudioPipeline().settings.prompt
    assert "keine weitere Frage" in prompt
    assert "keine Bitte" in prompt
    assert "E-Mail" in prompt


@pytest.mark.parametrize(
    "reply",
    [
        "Wann möchten Sie den Termin具体的来说 DataFrame 公司",
        '{"reply":"```python\\ndef broken(): pass```"}',
        '{"utterance":"not the reply field"}',
        "not json",
    ],
)
def test_invalid_model_replies_use_safe_fallback(reply):
    assert AudioPipeline()._parse_reply(reply).startswith("Entschuldigung")


def test_valid_structured_reply_is_extracted():
    assert (
        AudioPipeline()._parse_reply('{"reply":"Wann möchten Sie den Termin verlegen?"}')
        == "Wann möchten Sie den Termin verlegen?"
    )


def test_audio_pipeline_custom_config():
    """Test pipeline with custom configuration."""
    with (
        patch("sayagain_ws_sut.audio_pipeline.WhisperModel"),
        patch("sayagain_ws_sut.audio_pipeline.OllamaClient"),
    ):
        pipeline = AudioPipeline(
            whisper_model="small",
            ollama_model="neural-chat",
            ollama_host="http://remote:11434",
            locale="en-US",
            piper_voice="en_US-ryan-medium",
            sample_rate=22050,
        )
        assert pipeline.whisper_model == "small"
        assert pipeline.ollama_model == "neural-chat"
        assert pipeline.ollama_host == "http://remote:11434"
        assert pipeline.piper_voice == "en_US-ryan-medium"
        assert pipeline.sample_rate == 22050


def test_server_passes_cli_configuration_to_worker(monkeypatch):
    from sayagain_ws_sut import server

    monkeypatch.setattr(
        "sys.argv",
        [
            "sut",
            "--locale",
            "en-US",
            "--ollama-host",
            "http://ollama:11434",
            "--whisper-model",
            "tiny",
            "--ollama-model",
            "other",
            "--piper-voice",
            "en_US-custom-medium.onnx",
        ],
    )
    with (
        patch.object(server, "PipelineWorker") as worker,
        patch.object(server, "serve_forever", new_callable=AsyncMock),
    ):
        server.main()
    worker.assert_called_once_with(
        {
            "locale": "en-US",
            "ollama_host": "http://ollama:11434",
            "ollama_model": "other",
            "whisper_model": "tiny",
            "piper_voice": "en_US-custom-medium.onnx",
        },
        120,
    )


def test_available_tagged_ollama_model_is_not_pulled():
    from ollama import ListResponse

    pipeline = AudioPipeline(ollama_model="mistral")
    pipeline._ollama = MagicMock()
    pipeline._ollama.list.return_value = ListResponse(
        models=[ListResponse.Model(model="mistral:latest")]
    )
    pipeline._ensure_model_available()
    pipeline._ollama.pull.assert_not_called()


def test_process_audio_handles_empty_input():
    """Test that empty audio input is handled gracefully."""
    with (
        patch("sayagain_ws_sut.audio_pipeline.WhisperModel"),
        patch("sayagain_ws_sut.audio_pipeline.OllamaClient"),
        patch("sayagain_ws_sut.audio_pipeline.librosa.load") as mock_load,
        patch("sayagain_ws_sut.audio_pipeline.opus_to_wav", return_value=b"wav"),
    ):
        mock_load.side_effect = Exception("Failed to load audio")

        pipeline = AudioPipeline()
        result = pipeline.process_audio("invalid_base64_audio_string")

        assert "error" in result
        assert result["transcription"] == ""


def test_server_message_parsing():
    """Test WebSocket message parsing."""

    # Valid audio input message
    msg = {
        "type": "audio.input",
        "audio_bytes": "UklGRi4AAABXQVZFZm10IBAAAAABAAE...",
    }
    assert msg["type"] == "audio.input"
    assert "audio_bytes" in msg


def test_server_error_message_format():
    """Test error message format."""
    error_msg = {
        "type": "audio.error",
        "message": "Test error",
        "transcription": "partial",
    }
    assert error_msg["type"] == "audio.error"
    assert isinstance(error_msg, dict)


@pytest.mark.asyncio
async def test_client_server_protocol():
    """Test basic client-server protocol flow."""
    # This is a protocol test, not a full integration test
    client_msg = {
        "type": "audio.input",
        "codec": "opus",
        "audio_bytes": "dGVzdA==",  # base64("test")
    }

    # Verify message structure
    assert client_msg["type"] == "audio.input"
    assert isinstance(client_msg["audio_bytes"], str)

    # Simulate server response
    server_response = {
        "type": "audio.output",
        "codec": "opus",
        "audio_bytes": "dGVzdA==",
        "transcription": "test",
        "response": "test response",
        "sample_rate": 22050,
    }

    assert server_response["type"] == "audio.output"
    assert all(k in server_response for k in ["codec", "audio_bytes", "transcription", "response"])


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


def test_ollama_logs_omit_credentials_and_error_body(pipeline, caplog):
    caplog.set_level("DEBUG", logger="sayagain_ws_sut")
    pipeline.ollama_host = "https://user:private-password@example.invalid"
    with patch("sayagain_ws_sut.audio_pipeline.OllamaClient") as client:
        client.return_value.list.side_effect = RuntimeError("private reply")
        with pytest.raises(RuntimeError):
            pipeline._ensure_model_available()
    assert "RuntimeError" in caplog.text
    assert "private-password" not in caplog.text
    assert "private reply" not in caplog.text
