import ctypes as ct
from ctypes import wintypes as wt
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk
import re

win = ct.windll.user32
win.GetForegroundWindow.restype = wt.HWND
win.GetAncestor.restype = wt.HWND
events = queue.Queue()
shortcut = "Ctrl + Alt + Space"


def listen_keys():
    if not win.RegisterHotKey(None, 51, 0x4003, 32):
        events.put(("warning", "Shortcut busy. Use the record button."))
        return
    msg = wt.MSG()
    while win.GetMessageW(ct.byref(msg), None, 0, 0) > 0:
        if msg.message == 0x312:
            events.put(("toggle", win.GetForegroundWindow()))


def load():
    global model, sd, np
    try:
        import numpy as np
        import sounddevice as sd
        from faster_whisper import WhisperModel
        try:
            model = WhisperModel("base", device="cpu", compute_type="int8", local_files_only=True)
        except Exception:
            events.put(("status", "Downloading Whisper Base for first use..."))
            model = WhisperModel("base", device="cpu", compute_type="int8")
        events.put(("ready", None))
    except Exception as error:
        events.put(("error", str(error)))


def decode(audio, lang, clean):
    if not len(audio) or np.max(np.abs(audio)) < 0.002:
        return ""
    parts, _ = model.transcribe(audio, language=lang, beam_size=2,
                                vad_filter=True, condition_on_previous_text=False)
    result = " ".join(p.text.strip() for p in parts).strip()
    if clean:
        result = re.sub(r"(?i)\b(?:umm+|um|uh+)\b[, ]*", "", result)
        result = re.sub(r"(?i)[,.]? *\bnew paragraph\b[,.]? *", "\n\n", result)
        result = re.sub(r"(?i)[,.]? *\bnew line\b[,.]? *", "\n", result)
    return result.strip()


def transcribe(frames, lang, clean):
    try:
        audio = np.concatenate(frames).reshape(-1) if frames else np.array([])
        events.put(("text", decode(audio, lang, clean)))
    except Exception as error:
        events.put(("error", str(error)))


def toggle(window=None):
    global stream, started, target, frames
    if state == "ready":
        frames = []
        target = window if paste.get() else None
        try:
            stream = sd.InputStream(samplerate=16000, channels=1, dtype="float32",
                                    callback=lambda data, n, t, flags: frames.append(data.copy()))
            stream.start()
        except Exception as error:
            status.set(str(error))
            return
        started = time.monotonic()
        change("recording", "Listening...")
    elif state == "recording":
        stream.stop()
        stream.close()
        change("busy", "Transcribing on this laptop...")
        threading.Thread(target=transcribe, args=(frames, languages[language.get()], tidy.get()),
                         daemon=True).start()
        frames = []


def change(mode, message):
    global state
    state = mode
    status.set(message)
    active = mode == "recording"
    button.configure(text="Stop recording" if active else "Start recording",
                     bg="#ffad94" if active else mint,
                     state="normal" if mode in ("ready", "recording") else "disabled")


def copy():
    value = editor.get("1.0", "end-1c")
    if value:
        root.clipboard_clear()
        root.clipboard_append(value)
        status.set("Copied to clipboard.")


def deliver():
    if target != win.GetForegroundWindow() or any(win.GetAsyncKeyState(k) & 32768 for k in (16,17,18,91,92)):
        status.set("Focus changed or modifier held. Use Copy text.")
        return
    copy()
    for key, flag in [(17,0),(86,0),(86,2),(17,2)]:
        win.keybd_event(key, 0, flag, 0)
    status.set("Paste requested. Transcript remains on clipboard.")


def poll():
    while not events.empty():
        kind, data = events.get()
        if kind == "toggle":
            toggle(data)
        elif kind == "warning":
            hint.set(data)
        elif kind == "status":
            status.set(data)
        elif kind == "ready":
            change("ready", "Ready for dictation")
        elif kind == "error":
            change("ready" if "model" in globals() else "failed", data)
        elif kind == "text":
            change("ready", "Transcript ready" if data else "No speech detected. Try again.")
            if data:
                editor.delete("1.0", "end")
                editor.insert("1.0", data)
                if target and target != win.GetAncestor(wt.HWND(root.winfo_id()), 2):
                    deliver()
    if state == "recording":
        seconds = int(time.monotonic() - started)
        status.set(f"Recording   {seconds//60:02d}:{seconds%60:02d}   /   05:00")
        if seconds >= 300:
            toggle()
    root.after(60, poll)


def main():
    global root, editor, status, hint, button, language, tidy, paste, languages, mint
    root = tk.Tk()
    root.title("QuietType  |  Local dictation")
    root.geometry("560x570")
    root.minsize(490, 510)
    bg, mint, muted = "#101d24", "#84e5c4", "#b5cad1"
    root.configure(bg=bg, padx=26, pady=22)
    root.option_add("*Font", "{Segoe UI} 11")
    status = tk.StringVar()
    hint = tk.StringVar(value=shortcut + "   /   Press once to start, again to stop")
    def label(**opts):
        tk.Label(root, bg=bg, anchor="w", justify="left", **opts).pack(fill="x")
    label(text="QuietType", font=("Segoe UI", 25, "bold"), fg=mint)
    label(textvariable=hint, fg=muted)
    button = tk.Button(root, command=toggle, relief="flat", pady=10,
                       font=("Segoe UI", 13, "bold"), fg=bg, cursor="hand2")
    button.pack(fill="x", pady=(18,8))
    label(textvariable=status, fg="white", wraplength=430)
    row = tk.Frame(root, bg=bg)
    row.pack(fill="x", pady=12)
    languages = {"Auto detect":None,"English":"en","Hindi":"hi","Bengali":"bn","Spanish":"es","French":"fr"}
    language = tk.StringVar(value="Auto detect")
    ttk.Combobox(row, textvariable=language, values=list(languages), width=13,
                 state="readonly").pack(side="left")
    tidy, paste = tk.BooleanVar(value=True), tk.BooleanVar(value=False)
    for var, title in [(tidy,"Clean English"),(paste,"Auto-paste")]:
        tk.Checkbutton(row, text=title, variable=var, bg=bg, fg=muted, selectcolor=bg,
                       activebackground=bg, activeforeground=mint).pack(side="left", padx=6)
    label(text="LATEST TRANSCRIPT", fg=mint, font=("Segoe UI", 9, "bold"))
    editor = tk.Text(root, wrap="word", bg="#1c303b", fg="white", insertbackground=mint,
                     relief="flat", padx=14, pady=14, height=6, undo=True, font=("Segoe UI",13))
    editor.pack(fill="both", expand=True, pady=8)
    footer = tk.Frame(root, bg=bg)
    footer.pack(fill="x")
    ttk.Button(footer, text="Copy text", command=copy).pack(side="right")
    ttk.Button(footer, text="Clear", command=lambda:editor.delete("1.0","end")).pack(side="right",padx=8)
    tk.Label(footer, text="Whisper Base  /  Local CPU", bg=bg, fg=muted).pack(side="left")
    change("loading","Loading speech model...")
    for job in (listen_keys, load):
        threading.Thread(target=job, daemon=True).start()
    poll()
    root.mainloop()


if __name__ == "__main__":
    main()

