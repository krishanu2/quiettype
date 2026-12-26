"""Character n-gram language model for local transcript checks."""

import re
import unicodedata
import zlib
from functools import lru_cache
from pathlib import Path

# Whisper code, English label and FLORES-200 script variant.
TABLE = """af Afrikaans afr_Latn
sq Albanian als_Latn
am Amharic amh_Ethi
ar Arabic arb_Arab
hy Armenian hye_Armn
as Assamese asm_Beng
az Azerbaijani azj_Latn
ba Bashkir bak_Cyrl
eu Basque eus_Latn
be Belarusian bel_Cyrl
bn Bengali ben_Beng
bs Bosnian bos_Latn
br Breton -
bg Bulgarian bul_Cyrl
my Burmese mya_Mymr
yue Cantonese yue_Hant
ca Catalan cat_Latn
zh Chinese zho_Hans
hr Croatian hrv_Latn
cs Czech ces_Latn
da Danish dan_Latn
nl Dutch nld_Latn
en English eng_Latn
et Estonian est_Latn
fo Faroese fao_Latn
fi Finnish fin_Latn
fr French fra_Latn
gl Galician glg_Latn
ka Georgian kat_Geor
de German deu_Latn
el Greek ell_Grek
gu Gujarati guj_Gujr
ht Haitian-Creole hat_Latn
ha Hausa hau_Latn
haw Hawaiian -
he Hebrew heb_Hebr
hi Hindi hin_Deva
hu Hungarian hun_Latn
is Icelandic isl_Latn
id Indonesian ind_Latn
it Italian ita_Latn
ja Japanese jpn_Jpan
jw Javanese jav_Latn
kn Kannada kan_Knda
kk Kazakh kaz_Cyrl
km Khmer khm_Khmr
ko Korean kor_Hang
lo Lao lao_Laoo
la Latin -
lv Latvian lvs_Latn
ln Lingala lin_Latn
lt Lithuanian lit_Latn
lb Luxembourgish ltz_Latn
mk Macedonian mkd_Cyrl
mg Malagasy plt_Latn
ms Malay zsm_Latn
ml Malayalam mal_Mlym
mt Maltese mlt_Latn
mi Maori mri_Latn
mr Marathi mar_Deva
mn Mongolian khk_Cyrl
ne Nepali npi_Deva
no Norwegian nob_Latn
nn Norwegian-Nynorsk nno_Latn
oc Occitan oci_Latn
ps Pashto pbt_Arab
fa Persian pes_Arab
pl Polish pol_Latn
pt Portuguese por_Latn
pa Punjabi pan_Guru
ro Romanian ron_Latn
ru Russian rus_Cyrl
sa Sanskrit san_Deva
sr Serbian srp_Cyrl
sn Shona sna_Latn
sd Sindhi snd_Arab
si Sinhala sin_Sinh
sk Slovak slk_Latn
sl Slovenian slv_Latn
so Somali som_Latn
es Spanish spa_Latn
su Sundanese sun_Latn
sw Swahili swh_Latn
sv Swedish swe_Latn
tl Tagalog tgl_Latn
tg Tajik tgk_Cyrl
ta Tamil tam_Taml
tt Tatar tat_Cyrl
te Telugu tel_Telu
th Thai tha_Thai
bo Tibetan bod_Tibt
tr Turkish tur_Latn
tk Turkmen tuk_Latn
uk Ukrainian ukr_Cyrl
ur Urdu urd_Arab
uz Uzbek uzn_Latn
vi Vietnamese vie_Latn
cy Welsh cym_Latn
yi Yiddish ydd_Hebr
yo Yoruba yor_Latn"""
ROWS = [line.split() for line in TABLE.splitlines()]
NAMES = {code: name.replace("-", " ") for code, name, _ in ROWS}
CODES = [code for code, _, dataset in ROWS if dataset != "-"]
BINS = 65536


def features(text):
    text = (
        " "
        + re.sub(
            r"[\s\d.,!?;:。、؟]+", " ", unicodedata.normalize("NFC", text.casefold())
        ).strip()
        + " "
    )
    return [
        zlib.crc32(text[i : i + n].encode()) % BINS
        for n in (2, 3)
        for i in range(len(text) - n + 1)
    ]


@lru_cache(maxsize=1)
def weights():
    import numpy as np

    with np.load(Path(__file__).with_name("languages.npz"), allow_pickle=False) as data:
        if data["codes"].tolist() != CODES:
            raise ValueError("Language index mismatch")
        return data["weights"]


def predict(text):
    import numpy as np

    ids = features(text[:1500])
    if not ids:
        return None, 0
    scores = weights()[ids].mean(axis=0, dtype=np.float32)
    top = scores.argsort()[-2:]
    return CODES[top[-1]], float(scores[top[-1]] - scores[top[-2]])


def confident(text):
    if sum(ch.isalpha() for ch in text) < 16:
        return None
    code, margin = predict(text)
    return code if margin >= 0.25 else None


def drift(before, after):
    source, result = confident(before), confident(after)
    if source and result and source != result:
        return f"Possible language change: {NAMES[source]} → {NAMES[result]}"
    return ""
