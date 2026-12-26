import ctypes as ct
from ctypes import wintypes as wt
import queue
import threading
import time
import tkinter as tk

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
    button.configure(text="",
                     image=icons[active], fg_color="#b3261e" if active else mint,
                     hover_color="#921a14" if active else "#0842a0",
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
            change("ready", "Tap the mic to speak")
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
    import customtkinter as ui

    global icons, root, editor, status, hint, button, language, tidy, paste, languages, mint
    ui.set_appearance_mode("light")
    bg, panel, mint, muted = "#f0f4f9", "#ffffff", "#0b57d0", "#444746"
    root = ui.CTk(fg_color=bg)
    root.title("QuietType")
    area = wt.RECT()
    win.SystemParametersInfoW(48, 0, ct.byref(area), 0)
    scale = win.GetDpiForWindow(wt.HWND(root.winfo_id())) / 96 or 1
    height = max(480, min(550, int((area.bottom-area.top-80)/scale)))
    x = max(0, int((area.right-area.left-660*scale)/2))
    y = max(0, int((area.bottom-area.top-height*scale-40)/2))
    root.geometry(f"660x{height}+{x}+{y}")
    root.minsize(570, 480)

    def font(size, bold=False):
        return ("Segoe UI", size, "bold" if bold else "normal")

    def row(parent, color="transparent", **packing):
        box = ui.CTkFrame(parent, fg_color=color, corner_radius=18)
        box.pack(fill="x", **packing)
        return box

    def label(parent, value, size=14, color=muted, bold=False, **kwargs):
        return ui.CTkLabel(parent, text=value, font=font(size, bold), text_color=color, **kwargs)

    top = row(root, padx=26, pady=(18,14))
    logo = tk.Canvas(top, width=36, height=34, bg=bg, highlightthickness=0)
    logo.pack(side="left")
    for i, v in enumerate([6, 13, 9, 5]):
        logo.create_line(4+i*8,17-v,4+i*8,17+v,fill=["#4285f4","#ea4335","#fbbc04","#34a853"][i],width=6,capstyle="round")
    label(top,"QuietType",23,"#1f1f1f",True).pack(side="left")
    label(top,"●   On device",13,"#137333").pack(side="right")

    status = tk.StringVar()
    hint = tk.StringVar(value=shortcut + "   ·   Press to start or stop")
    deck = row(root,padx=22)
    label(deck,"",24,"#1f1f1f",False,textvariable=status,wraplength=505).pack(pady=(0,10))
    wave = tk.Canvas(deck,height=36,background=bg,highlightthickness=0)

    levels = [0.0]*160

    def draw():
        w, mid = wave.winfo_width(), wave.winfo_height()/2
        wave.delete("all")
        live = state == "recording"
        if not live:
            wave.pack_forget()
            root.after(150,draw)
            return
        if not wave.winfo_manager():
            wave.pack(fill="x",padx=56,pady=2)
        if live:
            levels.append(min(1,float(np.max(np.abs(frames[-1])))*7) if frames else 0)
            levels.pop(0)
        count = max(2,w//7-1)
        for i in range(count):

            h = levels[-min(160,count-i)]
            px = w/2+(i-(count-1)/2)*7
            length = 1+h*(mid-4)
            shade = "#1a73e8"
            wave.create_line(px,mid-length,px,mid+length,width=3,fill=shade,capstyle="round")
        root.after(65 if live else 300,draw)

    from PIL import Image, ImageDraw
    icons = []
    for stopped in (False, True):
        icon = Image.new("RGBA", (160,160))
        pen = ImageDraw.Draw(icon)
        if stopped:
            pen.rounded_rectangle((39,39,121,121),12,fill="white")
        else:
            pen.rounded_rectangle((57,12,103,96),23,fill="white")
            pen.arc((37,29,123,119),0,180,fill="white",width=10)
            pen.line((80,116,80,144),fill="white",width=10)
        icons.append(ui.CTkImage(light_image=icon,size=(36,36)))
    button = ui.CTkButton(deck,command=toggle,width=76,height=76,corner_radius=19,
                          text="",image=icons[0],fg_color=mint,background_corner_colors=(bg,bg,bg,bg))
    button.pack()
    label(deck,"",13,textvariable=hint).pack(pady=(7,0))
    controls = row(root,padx=26,pady=16)
    languages = {"Auto detect":None,"English":"en","Hindi":"hi","Bengali":"bn","Spanish":"es","French":"fr"}
    language = tk.StringVar(value="Auto detect")
    ui.CTkOptionMenu(controls,variable=language,values=list(languages),fg_color="#d3e3fd",text_color="#041e49",dropdown_fg_color="white",
                     button_color="#d3e3fd",button_hover_color="#c2d7f9",corner_radius=17,font=font(14),
                     width=138,height=34).pack(side="left")
    tidy, paste = tk.BooleanVar(value=True), tk.BooleanVar(value=False)
    for var,title in [(paste,"Auto-paste"),(tidy,"Clean English")]:
        ui.CTkSwitch(controls,text=title,variable=var,font=font(14),progress_color=mint,
                     fg_color="#747775",button_color="#ffffff",switch_width=39,switch_height=21).pack(side="right",padx=(15,0))
    paper = ui.CTkFrame(root,fg_color=panel,corner_radius=18)
    paper.pack(fill="both",expand=True,padx=22,pady=(0,22))
    bar = row(paper,padx=18,pady=(12,4))
    label(bar,"Transcript",16,"#202124",True).pack(side="left")
    words = tk.StringVar(value="0 words")
    label(bar,"",13,textvariable=words).pack(side="left",padx=12)
    for title, action, color in [("Copy text",copy,"#d3e3fd"),("Clear",lambda:editor.delete("1.0","end"),"transparent")]:
        ui.CTkButton(bar,text=title,command=action,fg_color=color,hover_color="#c2d7f9",text_color=mint,
                     width=82,height=34,corner_radius=17,font=font(14)).pack(side="right")
    editor = ui.CTkTextbox(paper,wrap="word",fg_color=panel,text_color="#202124",
                           font=font(18),height=60,undo=False)
    editor.pack(fill="both",expand=True,padx=13,pady=(0,12))
    placeholder = label(editor,"Your words will appear here.",17,"#676b70")
    placeholder.place(x=7,y=3)
    placeholder.bind("<Button-1>",lambda _:editor.focus_set())

    def count_words():
        value = editor.get("1.0","end-1c")
        n = len(value.split())
        words.set(f"{n} word" if n == 1 else f"{n} words")
        if value or root.focus_get() == editor._textbox:
            placeholder.place_forget()
        elif not placeholder.winfo_manager():
            placeholder.place(x=7,y=3)
        root.after(250,count_words)

    change("loading","Loading speech model...")
    for job in (listen_keys, load):
        threading.Thread(target=job, daemon=True).start()
    poll()
    draw()
    count_words()
    root.mainloop()


if __name__ == "__main__":
    main()

