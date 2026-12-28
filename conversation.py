"""Conservative cleanup for natural dictation. Never generate missing words."""

import re

# Avoid merging independent sentences, negation, deliberate emphasis or numbers.
STARTS = {
    "i",
    "i'm",
    "i’ll",
    "i'll",
    "i’d",
    "i'd",
    "we",
    "we're",
    "can",
    "could",
    "will",
    "would",
    "let",
    "you",
    "they",
    "he",
    "she",
    "it",
    "the",
    "a",
    "to",
    "please",
    "my",
    "मैं",
    "मुझे",
    "हम",
    "क्या",
    "आप",
    "আমার",
    "আমি",
    "আমরা",
    "তুমি",
    "আপনি",
}
PROTECTED = {
    "no",
    "not",
    "never",
    "very",
    "again",
    "don't",
    "can't",
    "नहीं",
    "मत",
    "না",
    "নয়",
    "নেই",
}
WORD = re.compile(r"[^\s.,!?;:।…—–-]+")
SEPARATOR = re.compile(r"[ ,\t…—–-]+")


def smooth(text):
    # A short prefix must be followed by the same beginning. Leave ordinary
    # hyphenated vocabulary and single repeated content words alone.
    text = re.sub(
        r"(?i)(?<![\w-])([a-z])[-–—]\s*(?:\1[-–—]\s*)*(\1[a-z]{2,})\b",
        lambda m: m[2].capitalize() if m[1].isupper() else m[2],
        text,
    )
    text = re.sub(
        r"(?i)(?<![\w-])([a-z]{2,4})(?:-\s+|[–—]\s*)(\1[a-z]{2,})\b", r"\2", text
    )
    for _ in range(4):
        parts = list(WORD.finditer(text))
        keys = [m[0].casefold() for m in parts]
        edits = []
        i = 0
        while i < len(parts):
            matched = False
            if keys[i] in STARTS:
                for n in range(min(5, (len(parts) - i) // 2), 0, -1):
                    a = keys[i : i + n]
                    if a != keys[i + n : i + 2 * n] or any(
                        k in PROTECTED or any(c.isdigit() for c in k) for k in a
                    ):
                        continue
                    if not all(
                        SEPARATOR.fullmatch(text[parts[j].end() : parts[j + 1].start()])
                        for j in range(i, i + 2 * n - 1)
                    ):
                        continue
                    if n == 1 and keys[i] in {
                        "it",
                        "he",
                        "she",
                        "they",
                        "you",
                        "will",
                        "would",
                        "please",
                        "my",
                    }:
                        continue
                    edits.append((parts[i + n - 1].end(), parts[i + 2 * n - 1].end()))
                    i += 2 * n
                    matched = True
                    break
            if not matched:
                i += 1
        if not edits:
            break
        for start, end in reversed(edits):
            text = text[:start] + text[end:]
    return text


# Orthographic variants of common terms from the MUCS training vocabulary.
# Match complete words only, including in scripts with combining marks.
EXTRA = {
    "hi": dict(
        zip(
            "क्लिक क्लिक् ट्यूटोरियल ट्यूटोरियल्स क्लास टाइप फाइल प्रोजेक्ट चार्ट कंडीशन डॉट सेल एरो बॉक्स लूप स्टेटमेंट इनपुट एंटर ऑब्जेक्ट जावा विंडो प्रोग्राम मेनू मेन्यू टेबल कोड लाइन वैल्यू टेक्स्ट डायलॉग ऑप्शन सिस्टम स्ट्रिंग मेथड स्पेस आउटपुट मैनेजर एडिटर व्यू डाउनलोड टर्मिनल वीडियो कलर डिफॉल्ट कमांड डिस्प्ले इमेज पैनल डबल पासवर्ड स्ट्रक्चर सेमीकोलन बार टूल सिलेक्ट सेलेक्ट ओपन प्रॉपर्टीज हाइफन नंबर टूलबार बेस टेस्ट फॉर्मेट स्टूडेंट वर्जन आइकन प्रिंट फंक्शन वेरिएबल बैंडविड्थ सर्च लेबल".split(),
            "click click tutorial tutorials class type file project chart condition dot cell arrow box loop statement input enter object Java window program menu menu table code line value text dialog option system string method space output manager editor view download terminal video color default command display image panel double password structure semicolon bar tool select select open properties hyphen number toolbar base test format student version icon print function variable bandwidth search label".split(),
            strict=True,
        )
    ),
    "bn": dict(
        zip(
            "ক্লিক টিউটোরিয়াল ক্লাস টাইপ চার্ট ডট সেল বক্স লুপ ইনপুট এন্টার অবজেক্ট জাভা উইন্ডো প্রোগ্রাম মেনু টেবিল লাইন টেক্সট অপশন সিস্টেম স্পেস আউটপুট ম্যানেজার এডিটর ডাউনলোড টার্মিনাল ভিডিও কমান্ড ডিসপ্লে ইমেজ সিলেক্ট ওপেন টেস্ট প্রিন্ট ফাংশন সার্চ ডেটা ডাটা স্ক্রিন".split(),
            "click tutorial class type chart dot cell box loop input enter object Java window program menu table line text option system space output manager editor download terminal video command display image select open test print function search data data screen".split(),
            strict=True,
        )
    ),
}

# Restrict the learned cleaner to optional English discourse markers, with
# punctuation on the right. Never allow free-form deletion by the classifier.
CUE = re.compile(r"(?i)(?<![\w'-])(well|you know|i mean|like|erm+|uh+|um+)\b")


def cue_features(text, m):
    cue = m[0].casefold()
    left = text[: m.start()].strip()
    right = text[m.end() :].strip()
    start = not left or left[-1] in ".!?"
    comma = right.startswith(",")
    pause = left.endswith(",")
    return {
        "cue:" + cue: 1,
        "first": int(start),
        "pause": int(pause),
        "comma": int(comma),
        "opening:" + cue: int(start and comma),
        "aside:" + cue: int(pause and comma),
        "followed:" + cue: int(comma),
    }


def markers(text, weights):
    if any(ch in text for ch in '"“”'):
        return text
    removed = []
    for m in CUE.finditer(text):
        tail = text[m.end() :]
        if not tail.startswith(", ") or len(tail.split()) < 3:
            continue
        prev = text[: m.start()].rstrip()
        if prev and prev[-1] not in ",.!?":
            continue
        if m[0].casefold() == "like":
            continue
        score = weights["bias"] + sum(
            weights.get(k, 0) * v for k, v in cue_features(text, m).items()
        )
        if score >= 2.2:
            removed.append((m.start(), m.end() + 2))
    for a, b in reversed(removed):
        rest = text[b:]
        if (a == 0 or text[:a].rstrip().endswith((".", "!", "?"))) and rest[
            :1
        ].islower():
            rest = rest[:1].upper() + rest[1:]
        text = text[:a] + rest
    return text


import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def marker_weights():
    return json.loads(
        Path(__file__).with_name("markers.json").read_text(encoding="utf8")
    )


def polish(text, english=True):
    if english:
        text = markers(text, marker_weights())
    return smooth(text)
