import ctypes as ct
import os
import queue
import threading
import time
import tkinter as tk
from ctypes import wintypes as wt
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ui
import win32gui
import win32process

import indic
import lingual
import studio
import vocabulary
from meeting import Meeting

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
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


def speech_model():
    size = profile.get("speech", "base")
    if size == "base" and profile.get("language") == "English":
        return "base.en"
    return size


def load():
    global model, sd, np, loaded_size
    try:
        import numpy as np
        import sounddevice as sd
        from faster_whisper import WhisperModel

        size = speech_model()
        if "model" in globals():
            del model
        for candidate in dict.fromkeys([size, "base", "small"]):
            try:
                model = WhisperModel(
                    candidate,
                    device="cpu",
                    cpu_threads=4 if candidate == "base.en" else 0,
                    compute_type="int8",
                    local_files_only=True,
                )
                if candidate == "base.en":
                    # Prepare CPU kernels before enabling the mic.
                    model.encode(np.zeros((80, 3000), dtype=np.float32))
                loaded_size = candidate
                break
            except Exception:
                continue
        else:
            raise RuntimeError("Cannot load cached Whisper models. Run Setup.cmd.")
        events.put(("ready", None))
    except Exception as error:
        events.put(("error", str(error)))


def decode(audio, lang, clean):
    if not len(audio) or np.max(np.abs(audio)) < 0.002:
        return ""
    if mode == "Command":
        lang = "en"
    if lang == "digits":
        from spoken_numbers import recognize

        return recognize(audio)
    if profile.get("noise"):
        from enhance import enhance

        audio = enhance(audio, real=True)
    if lang == "regional":
        if loaded_size != "base":
            raise ValueError(
                "India auto needs Whisper Base. Choose Base under Personalize → Models and restart."
            )
        from regional import detect

        lang = detect(model, audio)
    mixed = lang in ("hi-en", "bn-en")
    if mixed:
        lang = lang[:2]
        if len(audio) >= 24000:
            # Route confident complete English turns without transliterating them.
            mel = model.feature_extractor(audio[:96000])[:, :600]
            code, probability = model.model.detect_language(model.encode(mel))[0][0]
            if code == "<|en|>" and probability >= 0.92:
                lang = "en"
                mixed = False
    if lang in ("hi", "bn", "gu", "mr", "ta", "te") and (
        mixed or profile.get("specialists", True)
    ):
        if (indic.ROOT / (lang + ".onnx")).exists() and (
            indic.ROOT / (lang + ".json")
        ).exists():
            result = indic.transcribe(audio, lang)
            return (
                vocabulary.mixed(result, lang)
                if mixed and not profile.get("raw")
                else result
            )
        if mixed:
            raise ValueError("Install the regional models with install_indic.py.")
    indic.release()
    terms = list(studio.pairs(profile["dictionary"]).values())[:20]
    terms += list(vocabulary.PACKS[profile.get("pack", "General")].values())
    fast = profile.get("fast", False)
    guarded = loaded_size == "base.en" or (
        profile.get("fluent") and loaded_size == "base"
    )
    parts, _ = model.transcribe(
        audio,
        language=lang,
        beam_size=1 if fast else 2,
        temperature=0 if fast or guarded else (0.0, 0.2, 0.4),
        no_repeat_ngram_size=5 if guarded else 0,
        hotwords=", ".join(terms)[:250] if terms and mode != "Command" else None,
        vad_filter=True,
        condition_on_previous_text=False,
    )
    result = " ".join(p.text.strip() for p in parts).strip()
    return result.strip()


original_dictation = ""
last_dictation = ""
profile = studio.read()
session = []
undo_stack = []
mode = "Dictate"
style = "Standard"
meeting = None
badge = None
notice = ""
dialog = None


def persist():
    try:
        studio.save(profile)
        return True
    except Exception as error:
        messagebox.showerror("Profile could not be saved", str(error))


def value():
    return editor.get("1.0", "end-1c")


def replace(text):
    global last_dictation, original_dictation
    original_dictation = ""
    last_dictation = ""
    if value() and value() != text:
        undo_stack.append(value())
        del undo_stack[:-15]
    editor.delete("1.0", "end")
    editor.insert("1.0", text)


def remember(text, kind):
    if not text.strip():
        return
    item = [time.strftime("%d %b %Y  %H:%M"), kind, text]
    session.insert(0, item)
    del session[100:]
    if profile["keep"]:
        profile["history"] = session.copy()
        persist()


def popup(title):
    global dialog
    if dialog and dialog.winfo_exists():
        dialog.destroy()
    dialog = ui.CTkToplevel(root, fg_color="#f0f4f9")
    dialog.title(title)
    dialog.geometry("520x470")
    dialog.minsize(460, 390)
    dialog.after(120, dialog.lift)
    return dialog


def action(parent, title, fn, **opts):
    btn = ui.CTkButton(
        parent,
        text=title,
        command=fn,
        corner_radius=16,
        height=32,
        width=76,
        fg_color="#d3e3fd",
        hover_color="#bfd6fe",
        text_color="#0842a0",
    )
    btn.pack(**opts)
    return btn


def speech_options():
    if state != "ready":
        return
    d = popup("Speech options")
    area = ui.CTkScrollableFrame(d, fg_color="white", corner_radius=16)
    area.pack(fill="both", expand=True, padx=14, pady=12)
    pack = tk.StringVar(value=profile.get("pack", "General"))
    fast = tk.BooleanVar(value=profile.get("fast", False))
    raw = tk.BooleanVar(value=profile.get("raw", False))
    fluent = tk.BooleanVar(value=profile.get("fluent", False))
    live = tk.BooleanVar(value=profile.get("live", True))
    regional = tk.BooleanVar(value=profile.get("specialists", True))

    def label(text):
        ui.CTkLabel(
            area,
            text=text,
            wraplength=400,
            justify="left",
            anchor="w",
            text_color="#47566a",
        ).pack(fill="x", padx=14, pady=5)

    quality = tk.StringVar(value=profile.get("speech", "base"))
    label("Speech model")
    ui.CTkSegmentedButton(
        area, values=["base", "small"], variable=quality, selected_color="#0b57d0"
    ).pack(anchor="w", padx=14)
    label(
        "Base uses a dedicated model for English. Small is multilingual and takes longer."
    )
    label("Vocabulary for dictation and meetings")
    ui.CTkOptionMenu(area, variable=pack, values=list(vocabulary.PACKS)).pack(
        anchor="w", padx=14, pady=4
    )
    label(
        "Medical mode requires manual review. Always check specialist terms and numeric values."
    )
    for var, title in [
        (regional, "Use Indian language specialists"),
        (live, "Process dictation during pauses"),
        (fast, "Fast decoding for Whisper"),
        (fluent, "Conversation • longer pauses and restart cleanup"),
        (raw, "Keep original transcript • skip text cleanup"),
    ]:
        ui.CTkSwitch(area, text=title, variable=var).pack(anchor="w", padx=14, pady=7)
    label(
        "Original transcript skips filler removal, dictionary, style and snippet edits. The recognizer may still omit sounds. Choose India auto in the language list for Bengali, English, Gujarati, Hindi, Marathi, Tamil and Telugu. Requires Whisper Base. Hinglish and Banglish convert selected loanwords into English script."
    )

    def apply():
        if state != "ready":
            return
        if language.get() == "India auto" and quality.get() == "small":
            messagebox.showinfo(
                "Select language",
                "Choose English, Hinglish, Banglish or another language before switching to Small. India auto needs Base.",
                parent=d,
            )
            return
        profile.update(
            speech=quality.get(),
            pack=pack.get(),
            fast=fast.get(),
            live=live.get(),
            specialists=regional.get(),
            fluent=fluent.get(),
            raw=raw.get(),
        )
        persist()
        d.destroy()
        reload_speech()

    action(d, "Save options", apply, pady=(0, 12))


def reload_speech():
    if speech_model() != loaded_size:
        change("loading", "Switching speech model…")
        indic.release()
        threading.Thread(target=load, daemon=True).start()


def fix_term():
    if state != "ready":
        return
    d = popup("Fix a term")
    d.geometry("460x310")
    ui.CTkLabel(
        d,
        text="Replace this phrase in future dictations",
        font=("Segoe UI", 17, "bold"),
    ).pack(pady=18)
    heard = ui.CTkEntry(d, placeholder_text="What QuietType typed")
    correct = ui.CTkEntry(d, placeholder_text="What you meant")
    for entry in (heard, correct):
        entry.pack(fill="x", padx=24, pady=6)
    try:
        heard.insert(0, editor.get("sel.first", "sel.last").strip())
    except tk.TclError:
        pass
    note = ui.CTkLabel(
        d,
        text="Saved locally in Personalize. Applies to whole phrases.\nOriginal transcript mode skips replacements.",
        wraplength=400,
    )
    note.pack(pady=12)

    def save(event=None):
        a, b = heard.get().strip(), correct.get().strip()
        if not a or not b or "=" in a or a == b or "\n" in a:
            note.configure(
                text="Enter two different phrases without = in the first one."
            )
            return
        if a.casefold() in studio.pairs(
            profile["dictionary"]
        ) and not messagebox.askyesno(
            "Replace term", "Update the existing replacement?", parent=d
        ):
            return
        before = profile["dictionary"]
        rows = [
            line
            for line in before.splitlines()
            if line.partition("=")[0].strip().casefold() != a.casefold()
        ]
        profile["dictionary"] = "\n".join([*rows, a + " = " + b])
        if persist():
            d.destroy()
            status.set("Term added to dictionary")
        else:
            profile["dictionary"] = before

    action(d, "Save term", save)
    correct.bind("<Return>", save)


def learn():
    if state != "ready":
        return
    pairs = vocabulary.changes(last_dictation, value()) if last_dictation else []
    if not pairs:
        messagebox.showinfo(
            "Learn corrections",
            "Dictate, correct a short word or phrase in Transcript, then choose Learn corrections. For numbers or longer changes, use Personalize → Dictionary.",
        )
        return
    d = popup("Learn corrections")
    ui.CTkLabel(
        d,
        text="Select only replacements you always want.\nSaved under Personalize → Dictionary.",
        justify="left",
    ).pack(pady=12)
    area = ui.CTkScrollableFrame(d, fg_color="white")
    area.pack(fill="both", expand=True, padx=14)
    choices = []
    for a, b in pairs:
        choice = tk.BooleanVar(value=False)
        ui.CTkCheckBox(area, text=a + "  →  " + b, variable=choice).pack(
            anchor="w", padx=8, pady=9
        )
        choices.append((choice, a, b))

    def save():
        extra = [a + " = " + b for flag, a, b in choices if flag.get()]
        if extra:
            profile["dictionary"] = "\n".join([profile["dictionary"], *extra]).strip()
            persist()
            status.set("Dictionary updated")
        d.destroy()

    action(d, "Learn selected", save, pady=12)


def settings():
    if state != "ready":
        return
    d = popup("Personalize QuietType")
    tabs = ui.CTkTabview(d, fg_color="white", segmented_button_selected_color="#0b57d0")
    tabs.pack(fill="both", expand=True, padx=14, pady=10)
    fields = {}
    for name, info in [
        (
            "Dictionary",
            "Correct names and terms, one per line.\nquiet type = QuietType",
        ),
        (
            "Snippets",
            "Expand phrases. Use \\n for a line break.\nmy signature = Regards,\\nSam",
        ),
    ]:
        page = tabs.add(name)
        ui.CTkLabel(page, text=info, justify="left", anchor="w").pack(
            fill="x", padx=12, pady=10
        )
        box = ui.CTkTextbox(page, fg_color="#f0f4f9", wrap="word")
        box.pack(fill="both", expand=True, padx=10, pady=6)
        box.insert("1.0", profile[name.lower()])
        fields[name.lower()] = box
    page = tabs.add("Preferences")
    style_var = tk.StringVar(value=profile["style"])
    keep = tk.BooleanVar(value=profile["keep"])
    ui.CTkLabel(page, text="Writing style").pack(anchor="w", padx=12, pady=6)
    ui.CTkOptionMenu(
        page,
        values=["Automatic", "Standard", "Email", "Chat", "Code"],
        variable=style_var,
    ).pack(anchor="w", padx=12)
    ui.CTkLabel(
        page,
        text="Automatic uses the window title at shortcut start.\nCode skips speech cleanup.",
        justify="left",
    ).pack(anchor="w", padx=12, pady=8)
    ui.CTkSwitch(page, text="Keep history after I close QuietType", variable=keep).pack(
        anchor="w", padx=12, pady=10
    )
    ui.CTkLabel(
        page,
        text="Stores the last 100 entries under your Windows account.\nSwitching off removes saved history on Save.",
        justify="left",
    ).pack(anchor="w", padx=12)
    noise = tk.BooleanVar(value=profile.get("noise", False))
    ui.CTkSwitch(
        page, text="Reduce steady background noise (experimental)", variable=noise
    ).pack(anchor="w", padx=12, pady=10)
    page = tabs.add("Models")
    speech = tk.StringVar(value=profile.get("speech", "base"))
    writer = tk.StringVar(
        value=profile.get(
            "writer", "Auto" if profile.get("quality", True) else "Qwen 0.5B"
        )
    )
    ui.CTkLabel(
        page, text="Multilingual speech recognition", font=("Segoe UI", 16, "bold")
    ).pack(anchor="w", padx=12, pady=10)
    for name, desc in [
        ("base", "Whisper Base   ·   Fast, 145 MB"),
        ("small", "Whisper Small   ·   Larger, 484 MB"),
    ]:
        ui.CTkRadioButton(page, text=desc, variable=speech, value=name).pack(
            anchor="w", padx=12, pady=5
        )
    ui.CTkLabel(
        page, text="Local writing assistant", font=("Segoe UI", 16, "bold")
    ).pack(anchor="w", padx=12, pady=10)
    ui.CTkOptionMenu(page, variable=writer, values=["Auto", *studio.available()]).pack(
        anchor="w", padx=12, pady=4
    )
    ui.CTkLabel(
        page,
        text="Auto uses Llama for tone and summaries, Qwen for edits.\nOffline only. Changes apply when saved.",
        justify="left",
    ).pack(anchor="w", padx=12, pady=4)

    def apply():
        updates = {k: v.get("1.0", "end-1c") for k, v in fields.items()}
        try:
            for lines in updates.values():
                studio.pairs(lines)
        except ValueError as error:
            messagebox.showerror("Check your entries", str(error), parent=d)
            return
        if state != "ready":
            return
        if language.get() == "India auto" and speech.get() == "small":
            messagebox.showinfo(
                "Select language",
                "India auto requires Base. Select another language first.",
                parent=d,
            )
            return
        profile.update(
            updates,
            speech=speech.get(),
            noise=noise.get(),
            writer=writer.get(),
            style=style_var.get(),
            keep=keep.get(),
            history=session.copy() if keep.get() else [],
        )
        persist()
        d.destroy()
        reload_speech()

    action(d, "Save changes", apply, pady=(0, 14))


def history():
    if state != "ready":
        return
    d = popup("History")
    query = ui.CTkEntry(d, placeholder_text="Search transcripts")
    query.pack(fill="x", padx=16, pady=14)
    area = ui.CTkScrollableFrame(d, fg_color="white")
    area.pack(fill="both", expand=True, padx=16)

    def open_item(text):
        if state == "ready":
            replace(text)
            d.destroy()

    def render(*args):
        for child in area.winfo_children():
            child.destroy()
        for date, kind, text in session:
            if query.get().lower() in text.lower():
                action(
                    area,
                    date + "   ·   " + kind + "\n" + text.replace("\n", " ")[:45],
                    lambda t=text: open_item(t),
                    fill="x",
                    pady=4,
                )
        if not area.winfo_children():
            ui.CTkLabel(area, text="No matching transcripts").pack(pady=20)

    def clear():
        global last_dictation, original_dictation
        if messagebox.askyesno(
            "Clear history",
            "Delete saved and session history and undo entries?",
            parent=d,
        ):
            last_dictation = ""
            original_dictation = ""
            session.clear()
            undo_stack.clear()
            profile["history"] = []
            persist()
            render()

    query.bind("<KeyRelease>", render)
    render()
    action(d, "Clear history", clear, pady=10)


def rewrite(task):
    if state != "ready":
        return
    if task == "Undo":
        if undo_stack:
            editor.delete("1.0", "end")
            editor.insert("1.0", undo_stack.pop())
        else:
            status.set("Nothing to undo")
        return
    before = value()
    selected = editor._textbox.tag_ranges("sel")
    prefix = suffix = ""
    if selected:
        prefix = editor.get("1.0", selected[0])
        suffix = editor.get(selected[1], "end-1c")
        passage = editor.get(*selected)
    else:
        passage = before
    if not passage.strip():
        status.set("Add a transcript first")
        return
    suggest(before, passage, task, prefix, suffix, studio.choose(profile, task))


def suggest(before, passage, task, prefix, suffix, name):
    if task in ("Uppercase", "Lowercase", "Actions"):
        name = None
    change("busy", f"Editing with {name}…" if name else "Editing locally…")

    def run():
        try:
            indic.release()
            result = studio.writer(passage, task, style, name)
            events.put(
                ("suggestion", (before, result, task, prefix, suffix, passage, name))
            )
        except Exception as error:
            events.put(("error", str(error)))

    threading.Thread(target=run, daemon=True).start()


def review(before, after, task, prefix, suffix, passage, name):
    change("ready", "Review your suggestion")
    d = popup(task + "   ·   Review suggestion")
    if name:
        tools = ui.CTkFrame(d, fg_color="transparent")
        tools.pack(fill="x", padx=16, pady=(12, 0))
        ui.CTkLabel(tools, text=name + "   ·   Try another model").pack(side="left")

        def retry(other):
            if state == "ready" and before == value():
                if box.get("1.0", "end-1c") != after and not messagebox.askyesno(
                    "Discard edits?", "Replace this edited suggestion?", parent=d
                ):
                    return
                d.destroy()
                suggest(before, passage, task, prefix, suffix, other)

        for other in studio.available():
            if other != name:
                action(tools, other, lambda n=other: retry(n), side="right", padx=3)
    changes = studio.changed_details(passage, after, profile["dictionary"])
    summary = (
        "Check changed details: " + ", ".join(changes)[:105]
        if changes
        else "Check names, dates and meaning before applying."
    )
    warning = lingual.drift(passage, after) if name else ""
    if warning:
        summary = warning + ("\n" + summary if changes else "")
    ui.CTkLabel(
        d,
        text=summary,
        text_color="#a43c00" if changes or warning else "#444746",
        wraplength=440,
    ).pack(pady=(8, 0))
    original = ui.CTkTextbox(d, wrap="word", height=76, fg_color="#e1e9f5")
    original.pack(fill="x", padx=16, pady=(5, 0))
    original.insert("1.0", passage)
    original.configure(state="disabled")
    box = ui.CTkTextbox(d, wrap="word", font=("Segoe UI", 16))
    box.pack(fill="both", expand=True, padx=16, pady=16)
    box.insert("1.0", after)

    def accept():
        if state != "ready" or before != value():
            messagebox.showinfo(
                "Transcript changed",
                "Run this edit again on the current text.",
                parent=d,
            )
            return
        replace(prefix + box.get("1.0", "end-1c") + suffix)
        remember(value(), task)
        status.set("Edit applied")
        d.destroy()

    action(d, "Apply edit", accept, side="right", padx=16, pady=(0, 14))
    action(d, "Discard", d.destroy, side="right", pady=(0, 14))


def tools_menu():
    menu = tk.Menu(
        root,
        tearoff=False,
        font=("Segoe UI", 11),
        bg="white",
        activebackground="#d3e3fd",
        activeforeground="#041e49",
    )
    for task in [*studio.TASKS, "Uppercase", "Lowercase", "Undo"]:
        menu.add_command(label=task, command=lambda t=task: rewrite(t))
    menu.add_separator()
    menu.add_command(
        label="Review before cleanup…",
        command=lambda: review(
            value(), original_dictation, "Before cleanup", "", "", value(), None
        ),
        state="normal" if state == "ready" and original_dictation else "disabled",
    )
    menu.add_command(label="Learn corrections…", command=learn)
    menu.add_command(label="Export text…", command=export)
    menu.tk_popup(root.winfo_pointerx(), root.winfo_pointery())


def export():
    path = filedialog.asksaveasfilename(
        defaultextension=".txt", filetypes=[("Text", "*.txt")]
    )
    if path:
        Path(path).write_text(value(), encoding="utf8")


def floating():
    global badge
    # Native no-activate popup also stays visible over minimized windows.
    badge = tk.Toplevel(root)
    badge.withdraw()
    badge.overrideredirect(True)
    badge.attributes("-topmost", True)
    tk.Label(
        badge,
        textvariable=status,
        bg="#202124",
        fg="white",
        font=("Segoe UI", 11),
        padx=16,
        pady=8,
    ).pack()
    badge.update_idletasks()
    hwnd = win.GetAncestor(wt.HWND(badge.winfo_id()), 2)
    win32gui.SetWindowLong(hwnd, -20, win32gui.GetWindowLong(hwnd, -20) | 0x08000080)
    area = wt.RECT()
    win.SystemParametersInfoW(48, 0, ct.byref(area), 0)
    win32gui.SetWindowPos(
        hwnd, -1, (area.right - 320) // 2, area.bottom - 70, 320, 48, 0x0050
    )
    badge.deiconify()
    badge.bind("<Button-1>", lambda e: toggle())


def focus_id(hwnd):
    if not hwnd:
        return None
    thread, pid = win32process.GetWindowThreadProcessId(hwnd)
    if pid == os.getpid():
        return None

    class Info(ct.Structure):
        _fields_ = [
            ("size", wt.DWORD),
            ("flags", wt.DWORD),
            ("active", wt.HWND),
            ("focus", wt.HWND),
            ("other", wt.HWND * 4),
            ("rect", wt.RECT),
        ]

    info = Info()
    info.size = ct.sizeof(info)
    if win.GetGUIThreadInfo(thread, ct.byref(info)) and info.focus:
        return hwnd, info.focus, pid


def send_unicode(text):
    # Windows INPUT must match the size and alignment of its largest union member.
    class Key(ct.Structure):
        _fields_ = [
            ("vk", wt.WORD),
            ("scan", wt.WORD),
            ("flags", wt.DWORD),
            ("time", wt.DWORD),
            ("extra", ct.c_size_t),
        ]

    class Payload(ct.Union):
        _fields_ = [
            ("key", Key),
            ("mouse", ct.c_byte * (32 if ct.sizeof(ct.c_void_p) == 8 else 24)),
        ]

    class Input(ct.Structure):
        _fields_ = [("type", wt.DWORD), ("data", Payload)]

    units = memoryview(text.encode("utf-16-le")).cast("H")
    for offset in range(0, len(units), 64):
        if focus_id(win.GetForegroundWindow()) != target:
            return False
        keys = [
            Input(1, Payload(key=Key(0, unit, flags, 0, 0)))
            for unit in units[offset : offset + 64]
            for flags in (4, 6)
        ]
        batch = (Input * len(keys))(*keys)
        if win.SendInput(len(keys), batch, ct.sizeof(Input)) != len(keys):
            return False
    return True


def deliver():
    import win32clipboard as cb

    if (
        not target
        or target != focus_id(win.GetForegroundWindow())
        or any(win.GetAsyncKeyState(k) & 32768 for k in (16, 17, 18, 91, 92))
    ):
        status.set("Focus changed. Use Copy text.")
        return
    if value().isprintable():
        status.set(
            "Text sent"
            if send_unicode(value())
            else "Check the destination. Use Copy text if needed."
        )
        return
    try:
        cb.OpenClipboard()
        try:
            if cb.CountClipboardFormats() and not cb.IsClipboardFormatAvailable(13):
                status.set("Clipboard in use. Copy manually.")
                return
            previous = (
                cb.GetClipboardData(13) if cb.IsClipboardFormatAvailable(13) else None
            )
            # Avoid replacing richer data such as images, files or formatted documents.
            fmt = cb.EnumClipboardFormats(0)
            while fmt:
                if fmt not in (1, 7, 13, 16):
                    status.set("Rich clipboard protected. Copy manually.")
                    return
                fmt = cb.EnumClipboardFormats(fmt)
        finally:
            cb.CloseClipboard()
        copy()
        root.update_idletasks()
        sequence = win.GetClipboardSequenceNumber()
        for key, flag in [(17, 0), (86, 0), (86, 2), (17, 2)]:
            win.keybd_event(key, 0, flag, 0)

        def restore():
            try:
                cb.OpenClipboard()
                try:
                    if win.GetClipboardSequenceNumber() == sequence:
                        cb.EmptyClipboard()
                        if previous is not None:
                            cb.SetClipboardText(previous, 13)
                finally:
                    cb.CloseClipboard()
            except Exception:
                status.set("Could not restore clipboard")

        root.after(850, restore)
        status.set("Paste requested")
    except Exception:
        status.set("Clipboard busy. Copy manually.")


def toggle(window=None):
    global started, target, fragments, style, meeting, notice, badge
    if state == "ready":
        fragments = []
        notice = ""
        safe_to_insert = (
            profile.get("pack") != "Medical" and languages[language.get()] != "digits"
        )
        target = (
            focus_id(window)
            if paste.get() and mode == "Dictate" and safe_to_insert
            else None
        )
        style = (
            studio.context(window)
            if profile["style"] == "Automatic"
            else profile["style"]
        )
        if mode == "Dictate":
            hint.set(style + "   ·   " + shortcut + " to stop")
        try:
            answer = False
            if mode == "Meeting":
                answer = messagebox.askyesnocancel(
                    "Recording permission",
                    "Get permission from everyone before recording. Include all computer playback with your microphone?\n\nYes — mic and all speaker audio\nNo — microphone only\nCancel — do not record",
                )
                if answer is None:
                    return
            if (
                languages[language.get()] == "regional"
                and loaded_size != "base"
                and mode != "Command"
            ):
                status.set("India auto requires Base in Speech")
                return
            if mode == "Meeting" and languages[language.get()] == "digits":
                status.set("Choose a meeting language first")
                return
            meeting = Meeting(decode, languages[language.get()], events.put, answer)
            meeting.live = (
                mode == "Dictate"
                and profile.get("live", True)
                and languages[language.get()] != "digits"
            )
            meeting.patient = profile.get("fluent", False)
            meeting.start(sd)
            if mode == "Meeting":
                replace("")
        except Exception as error:
            meeting = None
            messagebox.showerror("Cannot start recording", str(error))
            return
        started = time.monotonic()
        change("recording", "Listening…")
        try:
            floating()
        except Exception:
            hint.set("Recording now. Press Ctrl + Alt + Space to stop.")
    elif state == "recording":
        if badge:
            badge.destroy()
            badge = None
        change("busy", "Transcribing on this laptop…")
        meeting.stop.set()


def change_mode(new):
    global mode
    if state != "ready":
        modes.set(mode)
        return
    mode = new
    hint.set(
        {
            "Dictate": shortcut + "   ·   Press to start or stop",
            "Meeting": "Mic or mic + speakers   ·   Transcript updates every 25 seconds",
            "Command": "Try “fix grammar”, “make it shorter”, “summarize” or “undo”",
        }[mode]
    )
    status.set(
        {
            "Dictate": "Tap the mic to speak",
            "Meeting": "Record a meeting",
            "Command": "Speak an editing command",
        }[mode]
    )


def poll():
    global meeting, notice, badge, target, last_dictation, original_dictation
    while not events.empty():
        kind, data = events.get()
        if kind == "toggle":
            toggle(data)
        elif kind == "warning":
            hint.set(data)
        elif kind == "status":
            status.set(data)
        elif kind == "ready":
            change("ready", "Tap the mic to speak")
            if loaded_size != speech_model():
                hint.set(
                    "Selected model unavailable. Loaded Whisper " + loaded_size.title()
                )
        elif kind == "error":
            change("ready" if "model" in globals() else "failed", "Unable to finish")
            messagebox.showerror("QuietType", data)
        elif kind == "suggestion":
            review(*data)
        elif kind == "segment":
            if mode == "Meeting":
                editor.insert(
                    "end",
                    data if profile.get("raw") else studio.apply_pack(data, profile),
                )
                editor.see("end")
            else:
                fragments.append(data.split("   ", 1)[1].strip())
                if mode == "Dictate" and state == "recording":
                    hint.set("… " + " ".join(fragments)[-52:])
        elif kind == "notice":
            notice = data
        elif kind == "finished":
            if badge:
                badge.destroy()
                badge = None
            meeting = None
            if mode == "Dictate":
                hint.set(style + "   ·   " + shortcut + " to dictate")
            if mode == "Meeting":
                remember(value(), "Meeting")
                change(
                    "ready",
                    "Meeting saved in History"
                    if value().strip()
                    else "No speech detected",
                )
            else:
                events.put(("text", " ".join(fragments)))
            if notice:
                target = None
                messagebox.showwarning("Recording issue", notice)
        elif kind == "text":
            change(
                "ready",
                "Transcript ready" if data else "No speech detected. Try again.",
            )
            if data and mode == "Command":
                task = studio.command(data)
                if task:
                    rewrite(task)
                else:
                    status.set("Command not recognized")
                    messagebox.showinfo(
                        "Voice commands",
                        "Heard: "
                        + data
                        + "\n\nSay one of these phrases:\n"
                        + "\n".join(studio.COMMANDS),
                    )
            elif data:
                selected = languages[language.get()]
                detected = None if selected == "en" else lingual.confident(data)
                use_english = (selected or detected) in (None, "en")
                text = studio.format_text(
                    data, profile, style, tidy.get() and use_english
                )
                if detected:
                    hint.set(
                        lingual.NAMES[detected]
                        + " text   ·   "
                        + style
                        + "   ·   "
                        + shortcut
                    )
                if text:
                    replace(text)
                    original_dictation = data
                    last_dictation = text
                    remember(text, style)
                    if target:
                        deliver()
                else:
                    status.set("No words after cleanup")
    if state == "recording":
        seconds = int(time.monotonic() - started)
        status.set(f"●  {mode}    {seconds // 60:02d}:{seconds % 60:02d}    ·    Stop")
    root.after(25, poll)


def change(mode, message):
    global state
    state = mode
    status.set(message)
    active = mode == "recording"
    button.configure(
        text="",
        image=icons[active],
        fg_color="#b3261e" if active else mint,
        hover_color="#921a14" if active else "#0842a0",
        state="normal" if mode in ("ready", "recording") else "disabled",
    )


def copy():
    value = editor.get("1.0", "end-1c")
    if value:
        root.clipboard_clear()
        root.clipboard_append(value)
        status.set("Copied to clipboard.")


def main():

    global \
        modes, \
        icons, \
        root, \
        editor, \
        status, \
        hint, \
        button, \
        language, \
        tidy, \
        paste, \
        languages, \
        mint
    ui.set_appearance_mode("light")
    bg, panel, mint, muted = "#f0f4f9", "#ffffff", "#0b57d0", "#444746"
    root = ui.CTk(fg_color=bg)
    root.title("QuietType")
    root.report_callback_exception = lambda typ, err, tb: messagebox.showerror(
        "QuietType", str(err)
    )
    area = wt.RECT()
    win.SystemParametersInfoW(48, 0, ct.byref(area), 0)
    scale = win.GetDpiForWindow(wt.HWND(root.winfo_id())) / 96 or 1
    height = max(480, min(620, int((area.bottom - area.top - 80) / scale)))
    x = max(0, int((area.right - area.left - 660 * scale) / 2))
    y = max(0, int((area.bottom - area.top - height * scale - 40) / 2))
    root.geometry(f"660x{height}+{x}+{y}")
    root.minsize(570, 480)

    def font(size, bold=False):
        return ("Segoe UI", size, "bold" if bold else "normal")

    def row(parent, color="transparent", **packing):
        box = ui.CTkFrame(parent, fg_color=color, corner_radius=18)
        box.pack(fill="x", **packing)
        return box

    def label(parent, value, size=14, color=muted, bold=False, **kwargs):
        return ui.CTkLabel(
            parent, text=value, font=font(size, bold), text_color=color, **kwargs
        )

    top = row(root, padx=26, pady=(12, 8))
    logo = tk.Canvas(top, width=36, height=34, bg=bg, highlightthickness=0)
    logo.pack(side="left")
    for i, v in enumerate([6, 13, 9, 5]):
        logo.create_line(
            4 + i * 8,
            17 - v,
            4 + i * 8,
            17 + v,
            fill=["#4285f4", "#ea4335", "#fbbc04", "#34a853"][i],
            width=6,
            capstyle="round",
        )
    label(top, "QuietType", 23, "#1f1f1f", True).pack(side="left")
    label(top, "●   On device", 13, "#137333").pack(side="right")

    session[:] = profile["history"].copy()
    action(top, "Personalize", settings, side="left", padx=(24, 6))
    action(top, "History", history, side="left")
    action(top, "Speech", speech_options, side="left", padx=6)
    modes = ui.CTkSegmentedButton(
        root,
        values=["Dictate", "Meeting", "Command"],
        command=change_mode,
        selected_color="#0b57d0",
        unselected_color="#e0e8f4",
        fg_color="#e0e8f4",
        unselected_hover_color="#c2d7f9",
        text_color="#202124",
        height=32,
        corner_radius=14,
    )
    modes.configure(selected_color="#a8c7fa", selected_hover_color="#b7d1fa")
    modes.set("Dictate")
    modes.pack(pady=(0, 8))
    status = tk.StringVar()
    hint = tk.StringVar(value=shortcut + "   ·   Press to start or stop")
    deck = row(root, padx=22)
    label(deck, "", 24, "#1f1f1f", False, textvariable=status, wraplength=505).pack(
        pady=(0, 10)
    )
    wave = tk.Canvas(deck, height=36, background=bg, highlightthickness=0)

    levels = [0.0] * 160

    def draw():
        w, mid = wave.winfo_width(), wave.winfo_height() / 2
        wave.delete("all")
        live = state == "recording"
        if not live:
            wave.pack_forget()
            root.after(150, draw)
            return
        if not wave.winfo_manager():
            wave.pack(fill="x", padx=56, pady=2)
        if live:
            sample = meeting.last if meeting else None
            levels.append(
                min(1, float(np.max(np.abs(sample))) * 7) if sample is not None else 0
            )
            levels.pop(0)
        count = max(2, w // 7 - 1)
        for i in range(count):
            h = levels[-min(160, count - i)]
            px = w / 2 + (i - (count - 1) / 2) * 7
            length = 1 + h * (mid - 4)
            shade = "#1a73e8"
            wave.create_line(
                px,
                mid - length,
                px,
                mid + length,
                width=3,
                fill=shade,
                capstyle="round",
            )
        root.after(65 if live else 300, draw)

    from PIL import Image, ImageDraw

    icons = []
    for stopped in (False, True):
        icon = Image.new("RGBA", (160, 160))
        pen = ImageDraw.Draw(icon)
        if stopped:
            pen.rounded_rectangle((39, 39, 121, 121), 12, fill="white")
        else:
            pen.rounded_rectangle((57, 12, 103, 96), 23, fill="white")
            pen.arc((37, 29, 123, 119), 0, 180, fill="white", width=10)
            pen.line((80, 116, 80, 144), fill="white", width=10)
        icons.append(ui.CTkImage(light_image=icon, size=(36, 36)))
    button = ui.CTkButton(
        deck,
        command=toggle,
        width=76,
        height=76,
        corner_radius=19,
        text="",
        image=icons[0],
        fg_color=mint,
        background_corner_colors=(bg, bg, bg, bg),
    )
    button.pack()
    label(deck, "", 13, textvariable=hint).pack(pady=(7, 0))
    controls = row(root, padx=26, pady=9)
    languages = {
        "Auto detect": None,
        "India auto": "regional",
        "Hinglish": "hi-en",
        "Banglish": "bn-en",
        "Numbers 1–10": "digits",
        **{label: code for code, label in lingual.NAMES.items() if code != "yue"},
    }
    language = tk.StringVar(value=profile.setdefault("language", "English"))

    def choose_language():
        if state != "ready":
            return
        d = popup("Dictation language")
        query = ui.CTkEntry(d, placeholder_text="Find a language by name or code")
        query.pack(fill="x", padx=16, pady=12)
        result = tk.Listbox(
            d,
            font=("Segoe UI", 12),
            borderwidth=0,
            highlightthickness=0,
            selectbackground="#d3e3fd",
            selectforeground="#041e49",
            activestyle="none",
        )
        scrollbar = ui.CTkScrollbar(d, command=result.yview)
        scrollbar.pack(side="right", fill="y")
        result.configure(yscrollcommand=scrollbar.set)
        result.pack(fill="both", expand=True, padx=(14, 0), pady=(0, 14))

        def update(*args):
            term = query.get().strip().casefold()
            result.delete(0, "end")
            for key, code in languages.items():
                if term in key.casefold() or term == code:
                    result.insert("end", key)
            if result.size():
                result.selection_set(0)

        def pick(*args):
            if result.curselection():
                if state != "ready":
                    return
                language.set(result.get(result.curselection()[0]))
                if language.get() == "Numbers 1–10":
                    hint.set("Practice only   ·   Say one English number from 1 to 10")
                elif language.get() == "India auto":
                    hint.set(
                        "Bengali · English · Gujarati · Hindi · Marathi · Tamil · Telugu"
                    )
                else:
                    hint.set(shortcut + "   ·   Press to start or stop")
                profile["language"] = language.get()
                persist()
                d.destroy()
                reload_speech()

        query.bind("<KeyRelease>", lambda e: update() if e.keysym != "Return" else None)
        query.bind("<Return>", pick)
        result.bind("<ButtonRelease-1>", pick)
        result.bind("<Return>", pick)
        update()
        d.after(200, query.focus_set)

    ui.CTkButton(
        controls,
        textvariable=language,
        command=choose_language,
        width=138,
        height=34,
        corner_radius=17,
        fg_color="#d3e3fd",
        hover_color="#c2d7f9",
        text_color="#041e49",
        font=font(14),
    ).pack(side="left")
    tidy, paste = tk.BooleanVar(value=True), tk.BooleanVar(value=False)
    for var, title in [(paste, "Auto-paste"), (tidy, "Clean English")]:
        ui.CTkSwitch(
            controls,
            text=title,
            variable=var,
            font=font(14),
            progress_color=mint,
            fg_color="#747775",
            button_color="#ffffff",
            switch_width=39,
            switch_height=21,
        ).pack(side="right", padx=(15, 0))
    paper = ui.CTkFrame(root, fg_color=panel, corner_radius=18)
    paper.pack(fill="both", expand=True, padx=22, pady=(0, 22))
    bar = row(paper, padx=18, pady=(12, 4))
    label(bar, "Transcript", 16, "#202124", True).pack(side="left")
    words = tk.StringVar(value="0 words")
    label(bar, "", 13, textvariable=words).pack(side="left", padx=12)
    for title, fn, color in [
        ("Copy text", copy, "#d3e3fd"),
        ("Clear", lambda: replace(""), "transparent"),
        ("Fix term", fix_term, "transparent"),
        ("Edit ▾", tools_menu, "transparent"),
    ]:
        ui.CTkButton(
            bar,
            text=title,
            command=fn,
            fg_color=color,
            hover_color="#c2d7f9",
            text_color=mint,
            width=72,
            height=34,
            corner_radius=17,
            font=font(14),
        ).pack(side="right")
    editor = ui.CTkTextbox(
        paper,
        wrap="word",
        fg_color=panel,
        text_color="#202124",
        font=font(18),
        height=60,
        undo=False,
    )
    editor.pack(fill="both", expand=True, padx=13, pady=(0, 12))
    placeholder = label(editor, "Your words will appear here.", 17, "#676b70")
    placeholder.place(x=7, y=3)
    placeholder.bind("<Button-1>", lambda _: editor.focus_set())

    def count_words():
        value = editor.get("1.0", "end-1c")
        n = len(value.split())
        words.set(f"{n} word" if n == 1 else f"{n} words")
        if value or root.focus_get() == editor._textbox:
            placeholder.place_forget()
        elif not placeholder.winfo_manager():
            placeholder.place(x=7, y=3)
        root.after(250, count_words)

    change("loading", "Loading speech model...")
    for job in (listen_keys, load):
        threading.Thread(target=job, daemon=True).start()
    poll()
    draw()
    count_words()

    def close():
        if state in ("recording", "busy"):
            if not messagebox.askyesno(
                "Exit QuietType", "Discard the current recording or edit and close?"
            ):
                return
            if meeting:
                meeting.stop.set()

        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    root.mainloop()


if __name__ == "__main__":
    main()
