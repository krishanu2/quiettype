# QuietType for Windows

Local voice dictation, writing assistance and meeting transcription. QuietType is an independent MIT-licensed desktop app.

![QuietType desktop app](preview.png)

## Start

On a configured laptop, double-click **Start QuietType.cmd**. Keep the launcher open while using QuietType. If you already have an older window open, close it before restarting. Use one instance at a time.

For a new installation, extract the source ZIP and install 64-bit Python 3.13 from python.org with Tk and the Python launcher. Double-click **Setup.cmd** once. It creates a local virtual environment and downloads roughly 6 GB of models plus dependencies. Alternatively run these commands in the extracted folder.

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe install_models.py
.\.venv\Scripts\python.exe install_indic.py
.\.venv\Scripts\python.exe quiettype.py
~~~

The pinned llama-cpp-python wheel targets CPython 3.13 on Windows x64. Allow microphone access for desktop apps in Windows Settings. Use your default microphone with 16 kHz mono input support. Some systems require the Microsoft Visual C++ 2015–2022 x64 runtime.

## Conversation mode

Open **Speech** and choose **small** for the tested configuration. Enable **Conversation** for longer pauses and repeated-start cleanup. Use **Keep original transcript** to skip text cleanup. Choose **Hinglish** or **Banglish** for mixed-language dictation. The app now checks for confident English turns in these modes. See [results and local comparison instructions](CONVERSATION.md).

## Real speech edition

- New profiles start in **English**. Base uses a dedicated offline [Base.en](https://huggingface.co/Systran/faster-whisper-base.en) model. Run Setup.cmd once to add it to an older install. If unavailable, QuietType falls back to a cached multilingual model. Select **Auto detect** for multilingual recognition.
- Select an incorrect term in Transcript, choose **Fix term**, then enter the preferred spelling. This affects future dictations. Review or remove replacements in Personalize → Dictionary.
- Use the language selector to choose Bengali, Gujarati, Hindi, Marathi, Tamil or Telugu. These selections use separate local IndicConformer speech models by default. Cold starts and switching languages can take several seconds. The model may produce text without punctuation.
- For switching languages between utterances, choose **India auto** with Whisper Base. It selects one of those six languages or English for each batch. For other languages, use the ordinary Auto detect option. The regional classifier is closed-set.
- **Hinglish** and **Banglish** use Hindi or Bengali recognition and convert selected borrowed words to English spelling. They cannot reliably capture arbitrary English sentences.
- In **Speech**, choose a vocabulary pack, enable faster decoding or turn on repeated-start cleanup. Vocabulary packs use a small list of hints and replacements. Medical mode disables automatic insertion. Check all numbers, negatives and terms.
- Correct the latest dictation in the editor, select **Edit → Learn corrections**, then check the replacements you want to save. Remove them from **Personalize → Dictionary**. This stores only approved phrase pairs. It does not tune voice weights.
- English dictation can start processing after one second of audio and a half-second pause. Other languages start after four seconds when a pause is detected. Conversation mode waits longer for pauses. The app previews completed chunks and processes any remaining audio when you stop. Disable processing during pauses under Speech for 25-second batches.
- **Numbers 1–10** is a separate Indian-English experiment for a single spoken number per recording. It never auto-pastes. Unrelated speech can be mistaken for a number.

Read [real speech results and dataset credits](REAL_SPEECH.md) for the model comparisons, limitations and reproduction commands.

## Dictate

1. Choose **Dictate** and click the blue microphone. Speak, then press Stop. The keyboard shortcut is **Ctrl + Alt + Space**. Press once to start and again to finish. You can also click the floating recording indicator to stop.
2. Review the result in the editor. **Clean English** handles common fillers, simple corrections and phrases such as “new paragraph”, “new line” and “bullet point”. Turn it off when those words should be typed literally.
3. To type into another app, enable **Auto-paste**, focus its text field and use the global shortcut. Keep the same field focused through transcription. Auto-paste resets to off when the app restarts. The main mic button always targets the editor.
4. Under **Personalize → Preferences**, choose Automatic, Standard, Email, Chat or Code. Automatic checks the foreground window title at shortcut start for familiar app names. Email formats basic greetings and sign-offs. Chat removes a trailing period. Code skips English cleanup. Automatic does not read your document or screen.

In **Dictionary**, enter a correction on each line, such as “quiet type = QuietType”. In **Snippets**, enter “my signature = Regards,\nSam”. Save, then dictate the trigger. Avoid using common words as triggers. Substitution happens after recognition, so check spelling variants if a trigger is missed.

## Edit with voice or mouse

Select part of the transcript, or leave it unselected for a full edit. Choose **Edit** or switch to **Command**, start the microphone and speak one of the English phrases below. Stop to run the command.

| Say | Result |
| --- | --- |
| Fix grammar | Grammar and spelling suggestion |
| Fix corrections | Resolve false starts and verbal corrections |
| Make it shorter | More concise version |
| Make it formal / Make it casual | Tone change |
| Summarize | Condensed notes |
| List action items | English sentences matching task phrases |
| Uppercase / Lowercase | Change case |
| Undo | Restore the prior transcript from the session stack |

Review suggestions before applying. AI edits can omit details or invent facts. Check names, deadlines and numbers carefully. Action items quote matching sentences and may miss implied commitments. Commands operate inside QuietType. They do not control other applications. Choose **Edit → Export text** for a plain text file.

## Meetings

Choose **Meeting**, start recording and confirm permission. Yes includes the microphone and all audio on the default Windows playback device using WASAPI loopback. No captures the microphone only. Cancel leaves recording off. Use headphones to reduce echo and close unrelated audio sources. Get consent from everyone involved.

The transcript updates in roughly 25-second batches plus processing time. Labels identify mic and playback, not individual speakers. Timestamps mark batch starts. Boundaries can split words. Silent playback periods may affect timing. Stop and wait for the last batch before closing. Use Edit for a summary, task candidates or export. Long summaries are generated in sections. There is no fixed recording length or word quota. If recognition falls far behind, capture stops and reports a partial recording.

## Models and privacy

Under **Personalize → Models**, select Whisper Base (default) or multilingual Small. Saving switches speech models locally. Auto uses Qwen 1.5B for grammar, shortening and spoken corrections, and Llama 3.2 1B for summaries and tone. You can select a specific installed writer, including the smaller Qwen 0.5B. Each review shows the source and a suggestion. Try a different model from there to regenerate from the original. Only one writer runs at a time. Missing writers fall back to another installed model. The app uses local files only. Run Setup.cmd to provision or repair missing files.

Review highlights some changed numbers, currency symbols, English dates, negations and dictionary terms. This is a heuristic. Reordered facts, amounts written in words and other languages can escape detection.

- [Whisper Base](https://huggingface.co/Systran/faster-whisper-base) and [Small](https://huggingface.co/Systran/faster-whisper-small) use the Hugging Face cache.
- [Qwen 1.5B](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) and [0.5B](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) use Q4_K_M files in %LOCALAPPDATA%\QuietType. The app verifies new downloads against pinned SHA-256 hashes.
- [Llama 3.2 1B Instruct](https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF) by Meta, quantized by bartowski, runs via llama.cpp. Built with Llama. [Llama 3.2 Community License](https://huggingface.co/meta-llama/Llama-3.2-1B-Instruct/blob/main/LICENSE.txt). Model weights are downloaded separately and are outside the app’s MIT license.
- Speech and writing run locally. The app does not save raw audio. The most recent 100 transcripts remain in session history. Persistent history is off by default. Enable it under Preferences to include the current session. History, preferences and phrase mappings saved to profile.dat use Windows DPAPI for the signed-in account. Programs running as that user may also access them.
- **Clear** empties the editor. **History → Clear history** removes saved and session history and the undo stack. It leaves the current editor contents, exports and Windows clipboard alone.
- Single-line printable text uses Windows Unicode input. Multiline paste uses the clipboard and attempts to restore plain text after 850 ms, skipping rich clipboards. Windows clipboard history and sync may retain copies. Direct input may fail in elevated apps, terminals or custom editors. Window and control checks cannot reliably distinguish fields in a browser. Avoid passwords, terminals and sensitive destinations. Use manual Copy text if needed.

## Tests

Run python -m unittest -v inside the configured environment. Tests use temporary storage and simulated audio sources. This release has not undergone a security audit. The MIT license covers QuietType code. Third-party libraries and model weights retain their respective licenses.


## Compare transcription quality

Use short 16-bit PCM WAV files under 25 seconds with UTF-8 reference text, for example 01.wav and 01.txt. Run python benchmark.py PATH_TO_FOLDER. To compare with Wispr Flow, include 01.wispr.txt for every clip, using its output for the same audio. Keep these private files outside the source repository.

The report measures normalized word error rate, clips flagged by the detail checker, and mean local decode time excluding model loading. It uses Standard style with English cleanup and your dictionary and snippets. It skips Wispr Flow unless every clip is paired. Use separate groups for names, amounts, noisy rooms, mixed languages and corrections. Keep a held-out set so tuning does not simply memorize the test. Check punctuation, meaning and time spent manually correcting each result separately.

## Multilingual training

Click the language control to search by language name or code. The choice persists locally. The installed Base and Small speech models offer 99 manual choices plus automatic detection. Accuracy varies by language. The text classifier also recognizes Cantonese, which has no dedicated token in these Whisper versions.

A local classifier checks the language of longer transcripts. QuietType uses a confident result to guide AI edits, flag possible changes of language and avoid English cleanup on non-English text. Short, mixed and closely related languages can be ambiguous. Select a language manually if needed. Voice editing commands remain English.

The experimental noise filter is available under Personalize → Preferences. Leave it off for normal dictation. See [training details, measured limitations and attribution](TRAINING.md). Model terms are listed in the training reports. The MIT license applies to source code.
