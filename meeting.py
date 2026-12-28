"""Capture microphone and optional Windows playback in bounded batches."""

import queue
import threading
import time
from collections import deque


class Meeting:
    def __init__(self, decode, lang, post, playback):
        self.decode, self.lang, self.post = decode, lang, post
        self.playback = playback
        self.buffers = {}
        self.streams = []
        self.stop = threading.Event()
        self.jobs = queue.Queue(maxsize=16)
        self.last = None
        self.live = False
        self.patient = False
        self.pa = None

    def start(self, sd):
        import numpy as np

        try:
            if self.playback:
                import pyaudiowpatch as pa

                self.pa = pa.PyAudio()
                dev = self.pa.get_default_wasapi_loopback()
                rate, channels = int(dev["defaultSampleRate"]), dev["maxInputChannels"]
                self.buffers["Speakers"] = (deque(), rate)

                def receive(data, n, info, flags):
                    samples = (
                        np.frombuffer(data, dtype=np.float32)
                        .reshape(-1, channels)
                        .mean(axis=1)
                    )
                    self.buffers["Speakers"][0].append(samples)
                    return None, pa.paContinue

                self.streams.append(
                    self.pa.open(
                        format=pa.paFloat32,
                        channels=channels,
                        rate=rate,
                        input=True,
                        input_device_index=dev["index"],
                        frames_per_buffer=2048,
                        stream_callback=receive,
                    )
                )
            self.buffers["Mic"] = (deque(), 16000)

            def mic(data, n, info, flags):
                self.last = data.copy().reshape(-1)
                self.buffers["Mic"][0].append(self.last)

            stream = sd.InputStream(
                samplerate=16000, channels=1, dtype="float32", callback=mic
            )
            self.streams.append(stream)
            stream.start()
        except Exception:
            self.close()
            raise
        threading.Thread(target=self.consume, daemon=True).start()
        threading.Thread(target=self.collect, daemon=True).start()

    def close(self):
        for stream in self.streams:
            stream.close()
        if self.pa:
            self.pa.terminate()

    def collect(self):
        start = time.monotonic()
        stamp = 0
        silence = 0
        try:
            while True:
                final = self.stop.wait(0.25 if self.live else 25)
                if self.live and not final:
                    elapsed = time.monotonic() - start - stamp
                    english = self.lang == "en"
                    blocks = list(self.buffers["Mic"][0])
                    if english and sum(map(len, blocks)) < 16000:
                        continue
                    if not english and elapsed < 4:
                        continue
                    import pauses

                    quiet = pauses.quiet(blocks)
                    silence = silence + 1 if quiet else 0
                    needed = 6 if self.patient else (2 if english else 1)
                    if silence < needed and elapsed < 18:
                        continue
                if final:
                    self.close()
                for name, (buf, rate) in self.buffers.items():
                    frames = [buf.popleft() for _ in range(len(buf))]
                    if frames:
                        self.jobs.put_nowait((stamp, name, frames, rate))
                if final:
                    break
                silence = 0
                stamp = int(time.monotonic() - start)
        except Exception as exc:
            self.post(("notice", str(exc) or "Meeting backlog full. Capture stopped."))
            if not self.stop.is_set():
                self.close()
        finally:
            self.jobs.put(None)

    def consume(self):
        import numpy as np

        while True:
            job = self.jobs.get()
            if job is None:
                self.post(("finished", None))
                return
            stamp, name, frames, rate = job
            try:
                data = np.concatenate(frames)
                if rate != 16000:
                    data = np.interp(
                        np.arange(0, len(data), rate / 16000),
                        np.arange(len(data)),
                        data,
                    ).astype("float32")
                text = self.decode(data, self.lang, False)
                if text:
                    self.post(
                        (
                            "segment",
                            f"[{stamp // 60:02}:{stamp % 60:02}] {name}   {text}\n\n",
                        )
                    )
            except Exception as exc:
                self.post(("notice", f"Missed {name} segment: {exc}"))
