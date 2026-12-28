"""Local vocabulary, mixed-script output, and explicit correction learning."""

import json
import re
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

PACKS = {
    "General": {},
    "Software": {
        "get hub": "GitHub",
        "git hub": "GitHub",
        "type script": "TypeScript",
        "java script": "JavaScript",
        "post gre s q l": "PostgreSQL",
        "cube er net ease": "Kubernetes",
        "pie torch": "PyTorch",
        "numpy": "NumPy",
        "docker": "Docker",
        "fast api": "FastAPI",
        "a p i": "API",
        "h t t p s": "HTTPS",
        "j son": "JSON",
        "open ai": "OpenAI",
        "vs code": "VS Code",
        "my sequel": "MySQL",
        "react native": "React Native",
        "python": "Python",
        "node js": "Node.js",
        "chat g p t": "ChatGPT",
    },
    "Business": {
        "e bit da": "EBITDA",
        "b to b": "B2B",
        "b to c": "B2C",
        "g s t": "GST",
        "k p i": "KPI",
        "r o i": "ROI",
        "c a c": "CAC",
        "i n r": "INR",
        "c r m": "CRM",
        "e r p": "ERP",
        "m r r": "MRR",
        "a r r": "ARR",
        "o k r": "OKR",
        "s a a s": "SaaS",
        "p and l": "P&L",
        "f y": "FY",
        "u p i": "UPI",
    },
    "Medical": {
        "e c g": "ECG",
        "e k g": "EKG",
        "m r i": "MRI",
        "c t scan": "CT scan",
        "h b a one c": "HbA1c",
        "h b a 1 c": "HbA1c",
        "c b c": "CBC",
        "b m i": "BMI",
        "i c u": "ICU",
        "e n t": "ENT",
        "c o p d": "COPD",
        "p c r": "PCR",
        "p t s d": "PTSD",
        "e e g": "EEG",
        "u s g": "USG",
        "c r p": "CRP",
        "b p": "BP",
    },
}
MIXED = {
    "hi": {
        "मीटिंग": "meeting",
        "मिटिंग": "meeting",
        "फाइल": "file",
        "फ़ाइल": "file",
        "रिपोर्ट": "report",
        "प्रोजेक्ट": "project",
        "ऑफिस": "office",
        "ईमेल": "email",
        "ई-मेल": "email",
        "लिंक": "link",
        "टीम": "team",
        "सॉफ्टवेयर": "software",
        "पेमेंट": "payment",
        "डेडलाइन": "deadline",
        "अपडेट": "update",
        "डॉक्यूमेंट": "document",
        "मैसेज": "message",
        "कोड": "code",
        "वेबसाइट": "website",
        "लैपटॉप": "laptop",
        "पासवर्ड": "password",
        "सर्वर": "server",
        "क्लाइंट": "client",
        "ऑनलाइन": "online",
    },
    "bn": {
        "মিটিং": "meeting",
        "ফাইল": "file",
        "রিপোর্ট": "report",
        "প্রজেক্ট": "project",
        "অফিস": "office",
        "ইমেইল": "email",
        "ইমেল": "email",
        "লিঙ্ক": "link",
        "লিংক": "link",
        "টিম": "team",
        "সফটওয়্যার": "software",
        "পেমেন্ট": "payment",
        "ডেডলাইন": "deadline",
        "আপডেট": "update",
        "ডকুমেন্ট": "document",
        "মেসেজ": "message",
        "কোড": "code",
        "ওয়েবসাইট": "website",
        "ল্যাপটপ": "laptop",
        "পাসওয়ার্ড": "password",
        "সার্ভার": "server",
        "ক্লায়েন্ট": "client",
        "অনলাইন": "online",
    },
}


@lru_cache(maxsize=1)
def learned():
    return json.loads(
        Path(__file__).with_name("hinglish.json").read_text(encoding="utf8")
    )


def mixed(text, code):
    import unicodedata

    from conversation import EXTRA

    norm = lambda s: unicodedata.normalize("NFC", s)
    table = {
        norm(k): v
        for k, v in {
            **(learned() if code == "hi" else {}),
            **MIXED[code],
            **EXTRA[code],
        }.items()
    }

    def convert(match):
        word = norm(match[0])
        if word in table:
            return table[word]
        if code == "bn":
            for ending in (
                "গুলোতে",
                "গুলো",
                "টির",
                "টার",
                "টাতে",
                "টিকে",
                "টায়",
                "টিতে",
                "টাকে",
                "টা",
                "টি",
                "ের",
                "তে",
            ):
                if word.endswith(ending) and word[: -len(ending)] in table:
                    return (
                        table[word[: -len(ending)]]
                        + "-"
                        + ("এর" if ending == "ের" else ending)
                    )
        return match[0]

    return re.sub(r"[^\s.,?!।;:()\[\]“”‘’]+", convert, text)


def changes(before, after):
    """Suggest only short replacements, leaving additions and deletions alone."""
    old, new = before.split(), after.split()
    if len(old) > 600 or len(new) > 600:
        return []
    result = []
    for tag, i, j, k, l in SequenceMatcher(
        None, old, new, autojunk=False
    ).get_opcodes():
        if tag != "replace" or max(j - i, l - k) > 4:
            continue
        a, b = (" ".join(part).strip(".,;:!?।") for part in [old[i:j], new[k:l]])
        if (
            a
            and b
            and a != b
            and max(len(a), len(b)) <= 48
            and not re.search(r"[=\\@]|\d", a + b)
        ):
            result.append((a, b))
    return list(dict.fromkeys(result))[:8]


def fluent(text):
    from conversation import smooth

    return smooth(text)
