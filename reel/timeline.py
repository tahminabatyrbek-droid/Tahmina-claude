"""Shared timeline: video and audio are both built from these numbers,
so every cut, whoosh and beat lines up exactly."""

FPS = 30
W, H = 1080, 1920
BPM = 120
BEAT = 60.0 / BPM            # 0.5 s

HOOK_START = 0.0             # «2027 жылы сені не күтіп тұрғанын білгің келе ме?»
INSTR_START = 3.0            # «Бір тілек тіле ❤️ Видеоны тоқтатып, скриншот жаса!»
SHUTTER_T = 4.75             # camera-shutter moment on «скриншот жаса!»
DREAMS_START = 6.0           # the drop: dream photos start
SLIDE = 3 * BEAT             # 1.5 s per dream
TRANS = 0.30                 # zoom-through transition length (centred on the cut)

# (file in photos/, title, emoji)
DREAMS = [
    ("01_uy.jpg",        "Армандағы үйіңді\nаласың",       "🏡"),
    ("02_kolik.jpg",     "Luxury көлік",                   "🏎"),
    ("03_millioner.jpg", "Миллионер\nболасың",             "💰"),
    ("04_maldiv.jpg",    "Мальдивке\nбарасың",             "🏝"),
    ("05_umra.jpg",      "Умраға\nбарасың",                "😍"),
    ("06_mahabbat.jpg",  "Махаббатыңды\nкездестіресің",    "❤️"),
    ("07_biznes.jpg",    "Жаңа бизнес\nашасың",            "💼"),
    ("08_sayahat.jpg",   "Шетелге\nсаяхат",                "✈️"),
    ("09_kvartira.jpg",  "Квартира\nаласың",               "🔑"),
    ("10_erkindik.jpg",  "Қаржылық\nеркіндік",             "💎"),
    ("11_tanymal.jpg",   "Танымал\nболасың",               "⭐"),
]

DREAMS_END = DREAMS_START + SLIDE * len(DREAMS)   # 22.5
CTA_START = DREAMS_END
END = CTA_START + 6.0                             # 28.5 s total


def cut_times():
    """Times of every hard visual change (for whooshes)."""
    t = [INSTR_START, DREAMS_START]
    t += [DREAMS_START + SLIDE * i for i in range(1, len(DREAMS))]
    t += [CTA_START]
    return t
