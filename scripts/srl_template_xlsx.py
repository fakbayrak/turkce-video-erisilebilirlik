"""SRL etiketleme şablonunu (json) elle doldurulacak xlsx'e çevirir. Kullanım (proje kökünden, SİSTEM Python'u; venv'de openpyxl yok):
python scripts/srl_template_xlsx.py data/annotations/srl_etiket_sablonu.json data/annotations/srl_etiket_sablonu.xlsx"""
import json
import sys

import openpyxl
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

src, out = sys.argv[1], sys.argv[2]
t = json.load(open(src, encoding="utf-8"))
roles = ["yuklem", "yuklem_yuzey", "ozne", "ozne_dusuk", "nesne", "alici", "arac", "yer", "zaman", "olumsuz", "edilgen", "kip", "bagli"]


def cell(v):
    if v is None:
        return ""
    if v is True:
        return "evet"
    if v is False:
        return "hayır"
    return v


wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Etiketleme"
hdr = ["No", "Cümle", "Çerçeve"] + roles + ["Durum", "Not"]
ws.append(hdr)
for c in ws[1]:
    c.font = Font(bold=True)
for s in t:
    for i, f in enumerate(s["onerilen"] or [{}], 1):
        ws.append([s["no"], s["cumle"], i] + [cell(f.get(r)) for r in roles] + ["", ""])
n = ws.max_row
yellow = PatternFill("solid", fgColor="FFF2CC")
for row in ws.iter_rows(min_row=2, max_row=n, min_col=4, max_col=len(hdr)):
    for c in row:
        c.fill = yellow
col = get_column_letter(len(hdr) - 1)
dv = DataValidation(type="list", formula1='"doğru,kısmen,yanlış"', allow_blank=True)
ws.add_data_validation(dv)
dv.add(f"{col}2:{col}{n}")
ws.column_dimensions["B"].width = 48
for i in range(4, len(hdr) + 1):
    ws.column_dimensions[get_column_letter(i)].width = 14
ws.freeze_panes = "D2"
k = wb.create_sheet("Nasıl")
for line in [
    "Sarı hücreler LLM önerisidir; yanlışsa doğrusunu yaz, boş olması gerekiyorsa sil.",
    "Durum: çerçevenin tamamı için doğru / kısmen / yanlış.",
    "Bir cümlede birden çok yüklem olabilir (zarf-fiil: -ıp, -arak): her biri ayrı satır, bagli=evet.",
    "ozne_dusuk=evet: özne cümlede yok, önceki cümleden taşındı. Edilgen cümlede (ekleniyor, yıkanıyor) özne taşınmaz.",
    "Eksik yüklem varsa yeni satır ekle (No ve Cümle aynı, Çerçeve yeni numara).",
    "Roller: ozne=ARG0/ARG1, nesne=ARG1, alici=ARG2 (kime), arac/yer/zaman=ARGM, olumsuz=ARGM-NEG.",
]:
    k.append([line])
k.column_dimensions["A"].width = 110
wb.save(out)
print(n - 1, "satır ->", out)
