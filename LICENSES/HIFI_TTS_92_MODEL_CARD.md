# Model card for hifi_tts_92 (medium)

Copied from the official `rhasspy/piper-voices` model card for
`en/en_US/hifi_tts_92/medium`.

Source: https://huggingface.co/rhasspy/piper-voices/raw/main/en/en_US/hifi_tts_92/medium/MODEL_CARD

* Language: en_US (English, United States)
* Speakers: 1
* Quality: medium
* Sample rate: 22,050 Hz

## Dataset

* URL: https://www.openslr.org/109/
* License: CC BY 4.0 (Hi-Fi Multi-Speaker English TTS Dataset, NVIDIA Corporation)
* Paper: Bakhturina, Lavrukhin, Ginsburg and Zhang, "Hi-Fi Multi-Speaker English TTS Dataset", Interspeech 2021, https://arxiv.org/abs/2104.01497

The voice is Cori Samuel, reader 92 of Hi-Fi TTS. Hi-Fi TTS is built from
LibriVox public-domain audiobooks, and this model uses her recordings from its
clean subset. Thank you, Cori.

## Training

Trained from scratch (MRD and SDP). Base model for fine-tuning, replacing
`lessac`.

Requires Piper 1.5 or higher.
