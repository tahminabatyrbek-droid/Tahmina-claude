"""Builds fullface-razbor.xmind (XMind 2020+ content.json and XMind 8 content.xml) and a PNG preview."""
import json, uuid, zipfile, html, subprocess

T = ("Фулфейс: таргет разбор", [
 ("1. Аудитория", [
   ("28–35: ерте профилактика", ["Ауырсыну: «шаршаған көрінемін»", "Қорқыныш: «табиғи болмай қалады»"]),
   ("36–50: қартаю белгілері ★ негізгі", ["Ауырсыну: бет «төмен түсіп» барады", "Қорқыныш: ауыр, қымбат, ұзақ қалпына келу"]),
   ("25–45: іс-шара алдында", ["Той, мереке, фотосессия", "Қорқыныш: «уақытында үлгермеймін»"]),
 ]),
 ("2. Не өтпейді", ["«Әдемі боласыз», «жасарасыз»", "«Фулфейс −20%» баға жарнамасы", "Филлер мен шприцтің жақын кадрлары", "Шамадан тыс өңделген беттер"]),
 ("3. Не өтеді: сенімге себептер", [
   "Дәрігердің өзі кадрда: біліктілігі, ұстанымы",
   "Клиенттердің видео отзывтары",
   ("Процесті түсіндіру", ["Консультация", "Бет анализі", "Жоспар", "Процедура", "Бақылау"]),
   "Сертификатталған препарат, лицензия",
   "Табиғилықты дәлелдеу: мимика сақталады",
 ]),
 ("4. Офферлер", ["«Бет анализі + жеке жоспар» консультациясы ★", "«Бір процедурада бүкіл бет»", "«Тойға 3 апта қалғанда»: маусымдық"]),
 ("5. Креатив идеялары", ["Хук: «Ерін емес, бүкіл бетіңіз шаршаған көрінсе»", "Миф/шындық", "Клиент тарихы: «3 жыл қорқып жүрдім…»", "Процесс монтажы: 15–20 сек", "Сұрақ-жауап: ауырта ма, қанша сақталады"]),
 ("6. Тыйым салынған", ["«Бұрын/кейін» фотолары", "Адамның жеке ерекшелігіне тікелей нұсқау", "«100% нәтиже», «10 жасқа жасарасыз»", "Лицензиясыз инъекция туралы жарнама"]),
 ("7. Таргет баптаулары", [
   "Гео: қала, радиусы 10–25 км",
   "Әйелдер 28–55 (тест: 28–35 / 36–55)",
   "Мақсат: директ немесе лид-форма (2–3 сұрақ)",
   "Тест: 3–4 креатив × 2 аудитория, 5–7 күн",
   "Ретаргетинг: видеоны 50%+ көргендерге",
 ]),
 ("8. Көрсеткіштер", ["Консультацияға жазылу құны", "Процедураға келу құны", "Өтінім → консультация конверсиясы", "Төмен болса: менеджер скрипті мен жауап жылдамдығы"]),
])

def norm(n): return (n, []) if isinstance(n, str) else (n[0], n[1])
def js(n):
    t, ch = norm(n)
    d = {"id": uuid.uuid4().hex, "class": "topic", "title": t}
    if ch: d["children"] = {"attached": [js(c) for c in ch]}
    return d
def xml(n):
    t, ch = norm(n)
    s = f'<topic id="{uuid.uuid4().hex}"><title>{html.escape(t)}</title>'
    if ch: s += '<children><topics type="attached">' + "".join(xml(c) for c in ch) + "</topics></children>"
    return s + "</topic>"

root = js(T); root["structureClass"] = "org.xmind.ui.map.unbalanced"
content = [{"id": uuid.uuid4().hex, "class": "sheet", "title": "Фулфейс", "rootTopic": root}]
cxml = ('<?xml version="1.0" encoding="UTF-8" standalone="no"?><xmap-content xmlns="urn:xmind:xmap:xmlns:content:2.0" '
        'xmlns:fo="http://www.w3.org/1999/XSL/Format" xmlns:svg="http://www.w3.org/2000/svg" xmlns:xhtml="http://www.w3.org/1999/xhtml" '
        f'xmlns:xlink="http://www.w3.org/1999/xlink" version="2.0"><sheet id="{uuid.uuid4().hex}">{xml(T)}<title>Фулфейс</title></sheet></xmap-content>')
man = ('<?xml version="1.0" encoding="UTF-8" standalone="no"?><manifest xmlns="urn:xmind:xmap:xmlns:manifest:1.0">'
       '<file-entry full-path="content.xml" media-type="text/xml"/><file-entry full-path="META-INF/" media-type=""/>'
       '<file-entry full-path="META-INF/manifest.xml" media-type="text/xml"/></manifest>')
with zipfile.ZipFile("fullface-razbor.xmind", "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("content.json", json.dumps(content, ensure_ascii=False))
    z.writestr("metadata.json", json.dumps({"creator": {"name": "mindmap", "version": "1.0"}}))
    z.writestr("manifest.json", json.dumps({"file-entries": {"content.json": {}, "metadata.json": {}}}))
    z.writestr("content.xml", cxml)
    z.writestr("META-INF/manifest.xml", man)

# PNG preview: root left, branches right
COL = ["#1E88E5", "#E8577D", "#2BB673", "#F39C12", "#8E44AD", "#E74C3C", "#16A085", "#34495E"]
def li(n, c):
    t, ch = norm(n)
    s = f'<li><span style="border-color:{c}">{html.escape(t)}</span>'
    if ch: s += "<ul>" + "".join(li(x, c) for x in ch) + "</ul>"
    return s + "</li>"
branches = "".join(f'<div class="br"><div class="h" style="background:{COL[i]}">{html.escape(norm(b)[0])}</div><ul>'
                   + "".join(li(x, COL[i]) for x in norm(b)[1]) + "</ul></div>" for i, b in enumerate(T[1]))
page = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="../carousel/fonts/fonts.css"><style>
*{{margin:0;padding:0;box-sizing:border-box}}body{{width:2000px;background:#F4F9FF;font-family:Montserrat;padding:60px;color:#0B2545}}
.root{{font-weight:900;font-size:52px;text-align:center;background:#0B2545;color:#fff;border-radius:28px;padding:28px;margin-bottom:44px}}
.grid{{columns:4;column-gap:30px}}.br{{break-inside:avoid;background:#fff;border-radius:22px;padding:22px;margin-bottom:30px;box-shadow:0 8px 24px rgba(11,37,69,.08)}}
.h{{color:#fff;font-weight:800;font-size:24px;border-radius:14px;padding:12px 16px;margin-bottom:12px}}
ul{{list-style:none;margin-left:14px}}li{{margin:8px 0}}li span{{display:inline-block;border-left:5px solid;padding:4px 10px;font-weight:600;font-size:18px;line-height:1.3;background:#F4F9FF;border-radius:0 8px 8px 0}}
</style></head><body><div class="root">{html.escape(T[0])}</div><div class="grid">{branches}</div></body></html>'''
open("preview.html", "w").write(page)
open("shot.js", "w").write("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:2000,height:800}});"
  "await p.goto('file://'+process.cwd()+'/preview.html');await p.evaluate(()=>document.fonts.ready);await p.screenshot({path:'fullface-razbor.png',fullPage:true});await b.close();})();")
subprocess.run(["node", "shot.js"], check=True)
print("ok")
