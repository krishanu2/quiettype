# Conversation and mixed-language evaluation

The default settings are unchanged. For the configuration tested here choose Small in Speech, enable Conversation, leave Fast off and select English or Hinglish. Keep Clean English enabled for English. Use Base for India auto. The Speech panel can switch models without restarting. Small takes longer and uses more memory. Conversation waits for six consecutive quiet checks before a live preview, up to the existing 18-second limit. Pauses do not end the recording.

To keep the recognizer output with no additional text cleanup, enable Keep original transcript. Recognition can still skip sounds or translate unfamiliar words. Edit → Review before cleanup lets you inspect the latest dictation before text formatting. This copy is in memory only. Review important facts before sending.

## Matched recordings

The comparison is against QuietType commit 6395027 with Base. The updated configuration uses Whisper Small, the conversation cleanup and the mixed-language router. This tests the combination of changes. Wispr Flow output was unavailable locally. No audio was uploaded.

Each column gives word edits for the old and new configurations against the same reference. Scoring uses case-folded, punctuation-normalized word distance. Filler removal can count against accuracy when the reference preserves fillers.

| Group | First 12 clips, old → new | Next 6 clips, old → new | Total reference words |
| --- | --- | --- | --- |
| AMI meetings | 45 → 39 | 31 → 37 | 302 |
| Acted restarts | 39 → 30 | 19 → 9 | 321 |
| Stuttering ASR | 24 → 7 | 5 → 5 | 145 |
| Hindi-English | 94 → 92 | 52 → 50 | 244 |
| All | 202 → 168 | 107 → 101 | 1,012 |

The 72 WAV files had unique SHA-256 hashes. We selected settings after looking at the first 48 clips. The next 24 were separate recordings, not necessarily separate speakers. The second set had fewer errors overall but more on meeting speech. A later trial with peak normalization, a wider beam and disabled voice filtering on the same meeting clips made 70 errors versus 76. That trial reused the evaluation recordings and is not shipped. Scores do not establish superiority over other products or real-world performance for any individual speaker.

## Training and data

- [AMI disfluent meetings](https://huggingface.co/datasets/JacobLinCool/ami-disfluent), first test shard, distinct speakers within each group, minimum six words. Natural meeting speech.
- [DisfluencySpeech](https://huggingface.co/datasets/amaai-lab/DisfluencySpeech), Apache 2.0. One actor recreating conversational speech. The marker classifier used the first training shard, 1,500 pairs and 2,087 candidate markers. On 250 text pairs (5,100 target words), errors fell from 550 to 342 when adding the marker and restart cleanup to basic cleanup. This measures text processing only. Audio tests use bracketed repairs and transcript C. To refit, run python train_markers.py FOLDER with the first training shard named dis_train.parquet and test shard named dis.parquet. Requires pyarrow and scikit-learn.
- [Stuttering ASR](https://huggingface.co/datasets/amansingh203/stuttering_asr), first 18 test rows. Its dataset card has little provenance information. Used for local evaluation only. This is not a clinical assessment. No claims about specific stuttering patterns or speaker diversity.
- [MUCS-Hinglish](https://huggingface.co/datasets/dianavdavidson/MUCS-Hinglish), first test shard. At least two words of each language, segment index 10 or higher, distinct speakers per group. Hinglish remains error-prone. Banglish suffix handling has unit tests only in this comparison.

The first, second and fourth sets used clips between two and eleven seconds. Inputs were converted locally to mono 16 kHz PCM. No audio, transcripts, local history or caches are redistributed.

## Offline comparison with existing outputs

For short 16 kHz mono 16-bit WAV files, put each recording and reference in a folder as conversation-01.wav and conversation-01.txt. Prefix Hindi-English clips with hinglish- and Bengali-English clips with banglish-. Other prefixes use English. To supply a previously obtained Wispr result, add conversation-01.wispr.json containing the fields sha256 (lowercase SHA-256 of the exact WAV bytes) and text (the corresponding output). The digest checks pairing, not how an output was produced.

Run python paired_eval.py FOLDER. This only runs QuietType and scores local files. It refuses mismatched hashes and skips the head-to-head result if any competitor file is missing. Do not put personal recordings or result files in the repository.
