# Model card for kerstin (medium)

Copied from the official `rhasspy/piper-voices` model card for
`de/de_DE/kerstin/medium`.

Source: https://huggingface.co/rhasspy/piper-voices/raw/main/de/de_DE/kerstin/medium/MODEL_CARD

* Language: de_DE (German, Germany)
* Speakers: 1
* Quality: medium
* Sample rate: 22,050 Hz

## Dataset

* URL: https://github.com/OHF-Voice/voice-datasets
* License: CC0

## Training

Finetuned from the U.S. English `hifi_tts_92` base model (medium quality; the
voice of Cori Samuel, Hi-Fi TTS reader 92), with MRD and SDP.

Requires Piper 1.5 or higher.

The base-model lineage carries a separate attribution obligation. Its model
card is retained at
[`HIFI_TTS_92_MODEL_CARD.md`](HIFI_TTS_92_MODEL_CARD.md).
