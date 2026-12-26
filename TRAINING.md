# Training report

QuietType trains two small components. The underlying Whisper, Qwen and Llama weights are unchanged. No user audio, clipboard content, history or exported notes entered training.

## Language identification

The classifier in lingual.py learns smoothed multinomial naive Bayes weights over hashed Unicode character bigrams and trigrams. It uses 96,709 development sentences in 97 language varieties from FLORES-200. It uses the Simplified Chinese and Gurmukhi Punjabi variants, for example. See the table in lingual.py for the full selection. Breton, Hawaiian and Latin are speech menu options without corresponding classifier labels.

On 98,164 separate devtest sentences, the classifier identified 96,819 correctly (98.63%). The margin threshold of 0.25 accepted 87,490 sentences, of which 87,478 were correct. Runtime also skips texts with fewer than 16 letters. Results measure identification of written benchmark sentences. They do not measure speech recognition, dialect coverage or accuracy on mixed-language conversations. See language_metrics.json for per-language counts.

## Noise filter

The second model learns time-frequency gains from 438 synthetic examples generated from the first six dev sentences for each of 73 eSpeak NG voice codes. Training mixes clean speech with white noise, low-pass noise or hum. The gain table estimates how much signal to retain from the noisy sample and its neighboring frames. The model is shared across languages. It has no speaker identities. Two problematic synthesizer configurations (fo and my) are excluded.

On 219 synthetic devtest samples, median signal-to-noise improvement was 5.52 dB and all samples improved on this metric. See noise_metrics.json for the voice list. This experiment uses the same synthesizer and noise families for training and evaluation. It cannot establish performance on real microphones.

A separate smoke test used four short English Windows speech synthesis clips with additive Gaussian noise at 0.65 times the clip standard deviation. Whisper Base made one word edit without filtering and three with filtering across 29 reference words. The unfiltered edit was the spelling of a number. Filtering produced a misheard time and changed an article. The filter therefore ships disabled. Evaluate on recordings in the intended environment before enabling it.

## Reproduce

Use a separate Windows Python 3.13 environment with NumPy and espeakng-loader 0.2.4. The latter is needed only to train the noise filter. From the project folder, run the following. These commands regenerate the weights and reports.

~~~powershell
python -m pip install numpy espeakng-loader==0.2.4
curl.exe -fL https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz -o flores.tar.gz
python train_languages.py flores.tar.gz
python train_noise.py flores.tar.gz
python -m unittest test_trained
~~~

## Credit and licensing

Training text comes from [FLORES-200](https://github.com/facebookresearch/flores/tree/main/flores200), Meta AI, NLLB Team, 2022, under [Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The trained artifacts languages.npz and noise_gain.npy are derived statistics and filter gains created by the QuietType contributors and released under the same license. Source sentences and synthetic recordings are not bundled. Training uses [eSpeak NG](https://github.com/espeak-ng/espeak-ng) through espeakng-loader, a separate training dependency.
