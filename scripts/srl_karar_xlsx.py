"""srl_karar.json -> data/annotations/srl_karar.xlsx (insan kararı). SİSTEM Python'u (venv'de openpyxl yok):
python scripts/srl_karar_xlsx.py
Sayfa "Karar": iki LLM'in ayrıştığı çerçeveler (A/B kör). Sayfa "Kontrol": uyuşanlardan rastgele 20."""
import json

import openpyxl
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

AD = {"yuklem": "yüklem", "ozne": "özne", "nesne": "nesne", "alici": "alıcı", "arac": "araç", "yer": "yer", "zaman": "zaman"}
rows = json.load(open("data/annotations/srl_karar.json", encoding="utf-8"))


def ozet(f):
    if not f:
        return "(bu yüklemi hiç çıkarmamış)"
    s = " · ".join(f"{AD[k]}: {f[k]}" for k in AD if f.get(k))
    return s + (" · OLUMSUZ" if f.get("olumsuz") else "")


def sayfa(ws, hdr, data, secenek, widths):
    ws.append(hdr)
    for c in ws[1]:
        c.font = Font(bold=True)
    for d in data:
        ws.append(d)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    col = chr(ord("A") + hdr.index(secenek))
    dv = DataValidation(type="list", formula1={"Hangisi doğru": '"A,B,ikisi de,hiçbiri"', "Doğru mu": '"evet,hayır"'}[secenek], allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"{col}2:{col}{ws.max_row}")
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(ord("A") + i)].width = w
    ws.freeze_panes = "A2"


wb = openpyxl.Workbook()
k = wb.active
k.title = "Karar"
data = []
for r in rows:
    if r["fark"]:
        a, b = (r["deepseek"], r["claude"]) if r["a_deepseek"] else (r["claude"], r["deepseek"])
        fark = ", ".join(AD.get(x, x) for x in r["fark"])
        data.append([r["no"], r["cumle"], ozet(a), ozet(b), fark, "", "", ""])
sayfa(k, ["No", "Cümle", "A", "B", "Fark", "Hangisi doğru", "Doğrusu (hiçbiri ise)", "Not"], data, "Hangisi doğru",
      [5, 40, 45, 45, 14, 13, 30, 20])
c = wb.create_sheet("Kontrol")
data = [[r["no"], r["cumle"], ozet(r["deepseek"]), "", "", ""] for r in rows if r.get("kontrol")]
sayfa(c, ["No", "Cümle", "Etiket", "Doğru mu", "Doğrusu (hayır ise)", "Not"], data, "Doğru mu", [5, 40, 50, 10, 30, 20])
n = wb.create_sheet("Nasıl")
for line in [
    "Her satır bir yüklem (kim, neyi, kime, nerede, ne zaman yapıyor). Aynı cümle birden çok satırda olabilir: her satır başka bir yüklem.",
    "Karar: iki etiketçi bu satırda ayrıştı. 'Fark' sütunu ayrıştıkları alanı gösterir. Doğru olanı seç: A, B, ikisi de (ikisi de kabul edilebilir) ya da hiçbiri (doğrusunu yaz).",
    "Kontrol: iki etiketçi aynı etiketi verdi. Doğruysa evet, değilse hayır ve doğrusu.",
    "Kural: -e/-a ekli öğe canlıysa alıcı (çocuğa), cansız ya da yönse yer (paraya, eve). Nesne yalnız yalın ya da -ı/-i ekli öğe.",
    "Takıldığın satırı boş bırakma: en yakın seçeneği seç, Not'a kısa yaz.",
]:
    n.append([line])
n.column_dimensions["A"].width = 120
wb.save("data/annotations/srl_karar.xlsx")
print("Karar:", k.max_row - 1, "satır, Kontrol:", c.max_row - 1, "satır -> data/annotations/srl_karar.xlsx")
