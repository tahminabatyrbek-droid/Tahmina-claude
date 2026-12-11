# «2027 жылы сені не күтіп тұр?» — Reels / TikTok

Дайын видео: `2027_armandar_reel.mp4` — 1080×1920, 9:16, 30 fps, 28.5 с, H.264 + AAC 320k.

## Құрылымы
| Уақыт | Кадр |
|---|---|
| 0–3 с | Hook: «2027 жылы сені не күтіп тұрғанын білгің келе ме?» |
| 3–6 с | «Бір тілек тіле ❤️ Видеоны тоқтатып, скриншот жаса!» + камера-кадр, shutter дыбысы (4.75 с) |
| 6–22.5 с | 11 арман, әрқайсысы 1.5 с (3 бит), zoom-through ауысулар + whoosh, drop 6.0 с-та |
| 22.5–28.5 с | CTA: «2027 жылы арманың орындалсын! ✨ Қандай арман түсті? Комментарийге жаз ❤️» |

## Өз фотоларыңды қою
`photos/` ішіндегі файлдарды сол аттармен ауыстыр (01_uy.jpg … 11_tanymal.jpg), сосын:

```bash
pip install pillow numpy scipy
python3 make_audio.py   # музыка + whoosh + shutter → build/soundtrack.wav
python3 render.py       # видео → 2027_armandar_reel.mp4  (≈1 мин)
python3 render.py --stills 7.2 13.0   # тек тест-кадрлар build/ ішіне
```
Фотолар ешқашан қиылмайды (толық күйінде карточкада көрсетіледі), мәтін фотоның сыртында тұрады.
Атаулар мен уақыт `timeline.py` ішінде.

## Шрифттер
Playfair Display, Montserrat (SIL Open Font License, Google Fonts). Эмодзи — Noto Color Emoji.

## Музыка
Барлық музыка мен дыбыс эффектілері `make_audio.py` арқылы синтезделген — авторлық құқық мәселесі жоқ.
Instagram/TikTok-та тренд әнді қосқың келсе, видеоны жүктегенде платформаның өз кітапханасынан таңдап, түпнұсқа дыбысты азайт.

## Уақытша фотолар (Wikimedia Commons, ашық лицензия)
Бұл — placeholder фотолар. Жариялағанда өз фотоларыңды қойған дұрыс; осыларды қалдырсаң, авторларын көрсет:
- 01 «Modern Luxury Villa Exterior with Pool» — Tuantranseo, CC BY 4.0
- 02 «Silver Ferrari Luxury Sports Car» — CC0
- 03 «Exchange Money Conversion to Foreign Currency» — epSos.de, CC BY 2.0
- 04 «Maldives-Vakarufalhi» — Civvi, CC BY-SA 3.0
- 05 «The Kaaba during Hajj (edited)» — Adli Wahid / Basile Morin, CC BY-SA 4.0
- 06 «Coppia a Piazza San Marco» — Matteo Zara, CC BY-SA 4.0
- 07 «Startup Business People Working on Laptop» — Rawpixel Ltd, CC BY 2.0
- 08 «Oia, Santorini HDR sunset» — Pedro Szekely, CC BY 2.0
- 09 «Section of a luxury living room area» — DBTechnology, CC BY-SA 4.0
- 10 «Hammock – Polynesia» — Chris McClave, CC BY 2.0
- 11 «Beach Please 2022 main stage» — Wikimedia Commons, CC BY-SA 4.0
