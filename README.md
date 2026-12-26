# QuietType 0.1 for Windows

Run Start QuietType.cmd. On another PC install 64-bit Python 3.13 with Tk and run
python -m pip install -r requirements.txt
from this extracted folder first. The first launch downloads Systran/faster-whisper-base
from Hugging Face if missing. Subsequent transcription runs on the CPU offline.
The MIT license covers this app. Dependencies and model retain their own licenses.

Allow desktop microphone access in Windows Settings. Use the default input device.
Press Ctrl+Alt+Space twice, once to start and once to finish. Limit 5 minutes.
The button always records to the editor. Each successful recording replaces the last.
Clean English removes um/uh and converts spoken new line and new paragraph to breaks.
Turn it off for literal phrases. Language and checkboxes reset on restart.

For direct typing, enable Auto-paste, click a text field, use the shortcut and
keep the same window and field focused through transcription. This replaces your
clipboard and sends Ctrl+V. Windows clipboard history or sync may keep copies.
Avoid sensitive fields and terminals. Elevated apps may reject simulated input.
Copy text manually if needed. The app does not save audio or transcripts to disk.
Close the window to exit. Only open one instance.

![QuietType window](preview.png)
