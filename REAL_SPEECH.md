# Real speech training and evaluation

The CPU training runs produced new components around frozen speech and writing models. They did not change Whisper, IndicConformer, Qwen or Llama weights. No personal dictations or user history went into training. The public repository contains parameters, rules and measurements without raw recordings.

## Recognition results

We used the first 48 training and 12 test recordings from seven Google FLEURS language archives. Training and testing use different speakers. This small deterministic subset is a development benchmark on read speech. English recordings are US English.

The regional classifier fits regularized least squares to pooled Whisper Base encoder features and combines the scores with native language probabilities. On up to six seconds from each of 84 clips, it classified 72 correctly versus 51 using the top native probability. It chooses within seven languages. For speech outside this set select Auto detect.

The first three test filenames sorted within each language provided the transcription sample. The full India auto route made 119 word edits versus 480 for Whisper Base over 442 reference words. Using the classifier with Whisper alone made 477 edits. Most of the improvement came from routing to specialist models. Repeated insertions can push word error rate above 100%. The original Whisper baseline used zero-temperature decoding. The full app uses its own fallback settings. No Wispr Flow comparison was conducted.

| Language | Base language hits /12 | Regional hits /12 | Base word edits | India auto edits | Words in 3 clips |
|---|---:|---:|---:|---:|---:|
| Bengali | 8 | 10 | 127 | 26 | 63 |
| English | 12 | 12 | 9 | 9 | 73 |
| Gujarati | 1 | 11 | 86 | 17 | 82 |
| Hindi | 10 | 10 | 98 | 6 | 93 |
| Marathi | 5 | 9 | 49 | 18 | 47 |
| Tamil | 6 | 11 | 53 | 22 | 37 |
| Telugu | 9 | 9 | 58 | 21 | 47 |

With known language, the six IndicConformer models made 269 edits over 1,413 words across all 72 non-English test clips. Manual selection avoids automatic language mistakes. Scores ignore punctuation and case.

## Other experiments

**Hinglish.** Paired clips from the first MUCS-Hinglish training shard provided 20 mappings. Training aligned Hindi CTC output with English reference tokens and retained repeated pairs with at least 85% agreement. The learned table alone reduced 221 edits to 214 over 401 words in 34 clips from 17 separate test speaker IDs. Training used 161 clips from 23 speaker IDs. Accuracy remains limited. Additional curated loanwords in the app are outside this test.

**Bengali-English speech.** A logistic regression classifier learned pause boundaries from 5,224 quarter-second windows of two training recordings. A local Silero voice activity detector supplied pseudo-labels. On a separate recording, 657 of 658 predicted pauses agreed with that detector, out of 958 teacher pauses. This measures agreement with software. The app also checks near-silence and imposes a maximum batch length. Banglish spelling rules are curated. Bengali-English transcription accuracy is unmeasured.

**Indian-English numbers.** A three-layer convolutional network trained for 20 epochs on 1,502 recordings and one speed and noise variant of each. It uses log-mel features and time masking. On the provided 376-clip stratified split, both the first kernel model and the network got 287 right. The network recognized 255 versus 249 on accelerated audio and 276 versus 270 with added hiss. The shipped threshold accepts 305 normal clips with 262 correct. This split informed model selection. Speaker independence is unverified. The task is one isolated number, not general Indian-English speech.

**Noise.** A spectral gain table trained on 336 FLEURS excerpts mixed with real office and street noise. On 84 separate clips mixed with kitchen and bus recordings, signal-to-noise ratio improved in 79 cases, with a median gain of 4.65 dB. This does not establish lower word error rates. The new filter remains opt-in. The original synthetic table is kept for reproducibility.

**Vocabulary and fluency.** Specialist packs use small hint lists and replacement rules. Repeated English start cleanup uses rules. Neither is a trained clinical or stuttering model. Incomplete thoughts are left unfinished to avoid inventing missing content.

## Sources

- [Google FLEURS, Conneau et al.](https://huggingface.co/datasets/google/fleurs), CC BY 4.0. [AI4Bharat IndicConformer 120M ONNX conversion by sulabhkatiyar](https://huggingface.co/sulabhkatiyar/indicconformer-120m-onnx), CC BY 4.0 per its model card. Setup verifies six separately downloaded models.
- [MUCS 2021, OpenSLR 104](https://www.openslr.org/104/) and [MUCS-Hinglish preparation](https://huggingface.co/datasets/dianavdavidson/MUCS-Hinglish). The original speech corpus uses CC BY-SA 4.0.
- [Indian English spoken digits, gradient-queen](https://huggingface.co/datasets/gradient-queen/spoken-digits-indian-english), CC0. [DEMAND, Thiemann, Ito and Vincent](https://zenodo.org/records/1227121), CC BY 4.0. Noise samples use channel 08 from four environments.
- QuietType contributors distribute regional.npz, field_gain.npy, numbers.npz, pauses.npy and hinglish.json under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Source code retains its MIT license.

## Reproduce

Use a disposable clone after Setup.cmd. Training overwrites generated parameters. Activate its Python environment and run in PowerShell. CPU implementations and package versions can affect results. Use an empty data folder outside the clone.

~~~powershell
python -m pip install soundfile pyarrow requests scikit-learn torch
$repo = $PWD.Path
New-Item -ItemType Directory ../speech-data
python fetch_speech.py ../speech-data/fleurs
Push-Location ../speech-data
python "$repo/fetch_noise.py"
python "$repo/fetch_extra.py"
Pop-Location
python train_regional.py ../speech-data/fleurs
python evaluate_indic.py ../speech-data/fleurs
python evaluate_routing.py ../speech-data/fleurs
python train_field.py ../speech-data
python train_numbers.py ../speech-data
python train_mixed.py ../speech-data
python train_pauses.py ../speech-data
python -m unittest -v
~~~

The files ending in _metrics.json contain the underlying counts.
