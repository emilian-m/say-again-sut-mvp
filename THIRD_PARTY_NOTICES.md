# Third-party notices

## Project license

The project's original code is licensed under **GPL-3.0-or-later**; see the root
[`LICENSE`](LICENSE). Dependencies, models, datasets, and generated outputs
remain under their respective licenses and terms.

## Direct runtime software

| Component | License | Use |
|---|---|---|
| [websockets](https://github.com/python-websockets/websockets) | BSD-3-Clause | WebSocket server |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT | speech-to-text wrapper |
| [ollama Python client](https://github.com/ollama/ollama-python) | MIT | LLM client |
| [librosa](https://librosa.org/) | ISC | WAV loading and resampling |
| [piper-tts / Piper engine](https://github.com/OHF-Voice/piper1-gpl) | GPL-3.0-or-later | speech synthesis |
| [FFmpeg](https://ffmpeg.org/) | license varies by build components | WAV/Ogg Opus conversion |

The GPL-3.0 license text is included in
[`LICENSES/GPL-3.0.txt`](LICENSES/GPL-3.0.txt). Distribution of a container or
other binary containing Piper must comply with the corresponding-source and
notice requirements. This project does not grant rights over a Piper voice
model.

## Runtime services and model artifacts

| Artifact | Reported license/terms | Notes |
|---|---|---|
| [Ollama](https://github.com/ollama/ollama) container/runtime | MIT | supplied by `ollama/ollama`; retain the exact image tag's notices when redistributing it |
| `qwen2.5:7b` Ollama model | [Apache-2.0](https://ollama.com/library/qwen2.5:7b-instruct/blobs/832dd9e00a68) | downloaded at runtime into a volume |
| `Systran/faster-whisper-small` CTranslate2 model (default) | [MIT](https://huggingface.co/Systran/faster-whisper-small) | downloaded on first SUT use |
| [de_DE-kerstin-medium](https://huggingface.co/rhasspy/piper-voices/tree/main/de/de_DE/kerstin/medium) Piper voice | direct dataset: CC0; base dataset: CC BY 4.0; model-weight rights not determined by Piper | downloaded for de-DE builds only; voice and base model cards retained in `LICENSES/` |
| [en_US-kristin-medium](https://huggingface.co/rhasspy/piper-voices/tree/6992629d6fdfcf57cbf19cae34e747a532a390f6/en/en_US/kristin/medium) | Bryce Beattie lists the voice as public domain. The LibriVox dataset is public domain. | en-US builds only. See [retained credits](LICENSES/KRISTIN_MODEL_CARD.md). |

Both voices come from Rhasspy's `piper-voices` revision
`6992629d6fdfcf57cbf19cae34e747a532a390f6`. The Kerstin card does not
name an individual model author. Rhasspy distributes the model.

### Unresolved licensing for German model weights

The right to redistribute or commercially use the `de_DE-kerstin-medium`
ONNX weights remains unverified. German Docker builds include these weights.
Obtain explicit permission or verify applicable model terms before distributing
the weights or images containing them. Dataset licenses alone do not establish
those rights.

The Kerstin model card identifies its direct voice dataset as CC0 and says the
voice was fine-tuned from `hifi_tts_92`. That base uses Hi-Fi TTS reader 92,
Cori Samuel, under CC BY 4.0 (NVIDIA Corporation). The retained model cards
provide the source, attribution, and license chain. Piper states that model
cards describe dataset licensing and do not themselves grant a license to
model weights. Preserve both cards with any redistributed voice copy and
obtain legal review before commercial redistribution if required.

## Distribution checklist

Before publishing a release or container image:

- retain the third-party notices and GPL text in the distribution;
- retain the applicable voice `MODEL_CARD`;
- document the exact dependency/image/model tags actually shipped;
- generate an SBOM because transitive OS and Python packages have additional
  licenses not fully enumerated here.

This file is a release inventory, not legal advice.
