# Third-party notices

## Project license

The project's original code is licensed under **GPL-3.0-or-later**; see the root
[`LICENSE`](LICENSE). Dependencies, models, datasets, and generated outputs
remain under their respective licenses and terms.

## Direct runtime software

| Component | License | Use |
|---|---|---|
| [websockets 17.4](https://github.com/python-websockets/websockets) | BSD-3-Clause | WebSocket server |
| [faster-whisper 1.2.1](https://github.com/SYSTRAN/faster-whisper) | MIT | speech-to-text wrapper |
| [ollama Python client 0.6.5](https://github.com/ollama/ollama-python) | MIT | LLM client |
| librosa [0.11.0](https://raw.githubusercontent.com/librosa/librosa/0.11.0/LICENSE.md) (Docker, Python 3.11), [1.0.1](https://raw.githubusercontent.com/librosa/librosa/1.0.1/LICENSE.md) (3.12), [1.1.0](https://raw.githubusercontent.com/librosa/librosa/1.1.0/LICENSE.md) (3.13+) | ISC | WAV loading and resampling |
| [piper-tts 1.9.2 / Piper engine](https://pypi.org/project/piper-tts/1.9.2/) | GPL-3.0-or-later | speech synthesis |
| [FFmpeg](https://ffmpeg.org/legal.html) | license varies by build components | WAV/Ogg Opus conversion |

Python package versions follow [uv.lock](uv.lock) and the licenses supplied with
the packages. Preserve Piper’s bundled g2pW Apache-2.0 notice as well.
FFmpeg comes from Debian without a package version pin. Check the installed
build and linked codecs before redistributing an image.

The GPL-3.0 license text is included in
[`LICENSES/GPL-3.0.txt`](LICENSES/GPL-3.0.txt). Distribution of a container or
other binary containing Piper must comply with the corresponding-source and
notice requirements. This project does not grant rights over a Piper voice
model.

## Runtime services and model weights

The demo uses mutable Ollama tags and Whisper model names. The entries
below identify the published license layers and conversion cards checked
for those selectors. The configuration does not pin the resolved model
digests or Hugging Face revisions.

| Artifact | Reported license/terms | Notes |
|---|---|---|
| [Ollama 0.40.25](https://raw.githubusercontent.com/ollama/ollama/v0.40.25/LICENSE) runtime (demo Compose) | MIT | supplied by `ollama/ollama`; retain the exact image tag's notices when redistributing it |
| [`qwen2.5:7b`](https://ollama.com/library/qwen2.5:7b/blobs/832dd9e00a68) | [Apache-2.0](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/main/LICENSE) | Reference profile |
| [`qwen2.5:3b`](https://ollama.com/library/qwen2.5:3b/blobs/b5c0e5cf74cf) | [Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE) | Lightweight profile. Noncommercial research or evaluation only. Commercial use requires a separate license from Alibaba Cloud. |
| [`Systran/faster-whisper-small`](https://huggingface.co/Systran/faster-whisper-small) | MIT | Reference profile, multilingual CTranslate2 conversion |
| [`Systran/faster-whisper-base`](https://huggingface.co/Systran/faster-whisper-base) | MIT | Lightweight profile, multilingual CTranslate2 conversion |

When redistributing Qwen 3B materials or derivatives, include the agreement,
mark modified files and supply the prescribed attribution in a `Notice` file
(section 3). Section 4(b) also requires attribution when using the model
or its outputs to develop or improve an AI model made available to others.

Ollama pulls the selected language model into its volume. The SUT caches
the selected speech recognition weights on first use. See also the
[original OpenAI Whisper license](https://github.com/openai/whisper/blob/main/LICENSE).
Record the resolved model digests and retain the terms for the actual files
shipped. Runtime licenses alone do not cover the weights.

## Piper voice weights

The evaluator builds with one caller voice and the SUT builds with one
receptionist voice. Each build selects the locale and verifies SHA-256
digests for its ONNX file and JSON configuration. Both use the same pinned
[Rhasspy voice revision](https://huggingface.co/rhasspy/piper-voices/tree/6992629d6fdfcf57cbf19cae34e747a532a390f6).

| Locale and role | Pinned model card | Source and rights |
|---|---|---|
| en-US caller | [en_US-norman-medium](https://huggingface.co/rhasspy/piper-voices/raw/6992629d6fdfcf57cbf19cae34e747a532a390f6/en/en_US/norman/medium/MODEL_CARD) | Bryce Beattie lists the voice as public domain. LibriVox recordings, public domain. |
| en-US receptionist | [en_US-kristin-medium](https://huggingface.co/rhasspy/piper-voices/raw/6992629d6fdfcf57cbf19cae34e747a532a390f6/en/en_US/kristin/medium/MODEL_CARD) | Bryce Beattie lists the voice as public domain. LibriVox recordings, public domain. |
| de-DE caller | [de_DE-thorsten-medium](https://huggingface.co/rhasspy/piper-voices/raw/6992629d6fdfcf57cbf19cae34e747a532a390f6/de/de_DE/thorsten/medium/MODEL_CARD) | Thorsten Voice dataset and Flemish `nl_BE-rdh-medium` base dataset, CC0. Weight rights unresolved. |
| de-DE receptionist | [de_DE-kerstin-medium](https://huggingface.co/rhasspy/piper-voices/raw/6992629d6fdfcf57cbf19cae34e747a532a390f6/de/de_DE/kerstin/medium/MODEL_CARD) | Direct dataset CC0. Base dataset CC BY 4.0. Weight rights unresolved. |

[Bryce Beattie’s voice releases](https://brycebeattie.com/files/tts/) are
the source for the English voice designations. The Kerstin card names no
individual model author. Kerstin was fine-tuned from
[hifi_tts_92](https://huggingface.co/rhasspy/piper-voices/raw/6992629d6fdfcf57cbf19cae34e747a532a390f6/en/en_US/hifi_tts_92/medium/MODEL_CARD), trained on
Cori Samuel’s recordings as reader 92 of the [Hi-Fi Multi-Speaker English
TTS Dataset](https://www.openslr.org/109/), NVIDIA Corporation,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

**Unresolved German weight rights.** Dataset terms and the engine GPL do
not establish permission to redistribute or commercially use the Thorsten
or Kerstin weights. Verify terms or obtain permission before distributing
either ONNX file or a German image containing it. Preserve the voice and
base model cards and applicable attribution.

See [receptionist pins](sayagain_ws_sut/provision_voice.py) and retained
[Kristin credits](LICENSES/KRISTIN_MODEL_CARD.md), [Kerstin card](LICENSES/KERSTIN_MODEL_CARD.md)
and [base card](LICENSES/HIFI_TTS_92_MODEL_CARD.md).

## Frontend and bundled assets

The SUT serves WebSocket calls. The companion evaluator builds and distributes
the dashboard, icons, branding and standalone replay. See its
`THIRD_PARTY_NOTICES.md` and `dashboard/package-lock.json` when shipping the
combined demo. These frontend packages are outside the SUT image.

## Generated output

Synthesized speech, transcriptions, dialogue, judge responses and reports
are outputs. The software license alone does not determine rights in those
outputs. Review model terms, input permissions, personal data and voice
rights before sharing. A replay also contains software and artwork whose
notices and permissions still apply independently.

## Distribution checklist

Before publishing a release or container image:

- retain the third-party notices and GPL text in the distribution;
- retain the applicable voice `MODEL_CARD`;
- document the exact dependency/image/model tags actually shipped;
- generate an SBOM because transitive OS and Python packages have additional
  licenses not fully enumerated here.

This file is a release inventory, not legal advice.
