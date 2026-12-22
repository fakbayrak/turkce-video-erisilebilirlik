"""Sonuç raporunu (docs/rapor/sonuc_raporu.md) 2209-A şablonuyla .docx ve .pdf yapar.
Kullanım: python scripts/build_report.py   (sistem Python'u, python-docx gerekir; PDF için Word COM)
"""
import re, subprocess, unicodedata, sys
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Cm

ROOT = Path(__file__).resolve().parent.parent
MD = ROOT / "docs/rapor/sonuc_raporu.md"
TPL = ROOT / "docs/basvuru/2209-a_sonuc_raporu_formati.docx"
OUT = ROOT / "docs/rapor/Sonuc_Raporu_Faruk_Akbayrak.docx"
FONT = "Arial"
SIZES = {1: 14, 2: 13, 3: 12, 4: 12}

def setfont(run, size=None, name=FONT):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if size: run.font.size = Pt(size)

TOK = re.compile(r"(\[\[BEKLİYOR[^\]]*\]\]|\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*?\*|\[[^\]]+\]\([^)]+\)|<br>)")
def inline(p, text, size=12, bold=False, italic=False):
    # kod içindeki * italik/kalın sayılmasın: yer tutucuyla koru, kod dalında geri koy
    text = re.sub(r"`[^`]+`", lambda m: m[0].replace("*", "\x00"), text)
    for part in TOK.split(text):
        if not part: continue
        if part == "<br>":
            p.add_run().add_break(); continue
        r = None
        if part.startswith("[[BEKLİYOR"):
            r = p.add_run(part); r.font.highlight_color = WD_COLOR_INDEX.YELLOW
        elif part.startswith("**"):
            inline(p, part[2:-2], size, True, italic); continue
        elif part.startswith("`"):
            r = p.add_run(part[1:-1].replace("\x00", "*")); setfont(r, size - 2, "Consolas"); r.bold = bold; r.italic = italic; continue
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            inline(p, part[1:-1], size, bold, True); continue
        elif part.startswith("["):
            m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", part)
            r = p.add_run(f"{m[1]} ({m[2]})")
        else:
            r = p.add_run(part)
        setfont(r, size); r.bold = bold; r.italic = italic

def para(doc, text, size=12, style=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY, **kw):
    p = doc.add_paragraph(style=style)
    if align is not None: p.alignment = align
    p.paragraph_format.space_after = Pt(6)
    inline(p, text, size, **kw)
    return p

def borders(tbl):
    tblPr = tbl._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for e in ("top", "left", "bottom", "right", "insideH", "insideV"):
        x = OxmlElement(f"w:{e}"); x.set(qn("w:val"), "single"); x.set(qn("w:sz"), "4"); x.set(qn("w:color"), "000000"); b.append(x)
    tblPr.append(b)

def table(doc, rows):
    n = max(len(r) for r in rows)
    if doc.paragraphs: doc.paragraphs[-1].paragraph_format.keep_with_next = True  # başlık/giriş tablodan kopmasın
    t = doc.add_table(rows=len(rows), cols=n); borders(t)
    for i, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if i == 0: trPr.append(OxmlElement("w:tblHeader"))
    t.autofit = True
    for i, r in enumerate(rows):
        for j in range(n):
            c = t.cell(i, j); p = c.paragraphs[0]
            inline(p, r[j] if j < len(r) else "", 9 if n > 5 else 10, bold=(i == 0))
            if i < 2 or len(rows) <= 9 and i < len(rows) - 1: p.paragraph_format.keep_with_next = True  # küçük tablo sayfada bölünmesin
    doc.add_paragraph().paragraph_format.space_after = Pt(4)

def cells(line): return [c.strip() for c in line.strip().strip("|").split("|")]

def fill(cell, text):
    p = cell.paragraphs[0]
    for r in list(p.runs): r._element.getparent().remove(r._element)
    inline(p, text, 12)

def footer_page_number(doc):
    p = doc.sections[0].footer.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(); setfont(r, 10)
    for t, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if t:
            e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), t)
        else:
            e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt
        r._element.append(e)

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    lines = MD.read_text(encoding="utf-8").splitlines()
    pending = re.findall(r"\[\[BEKLİYOR[^\]]*\]\]", "\n".join(lines))
    print(f"Kalan BEKLİYOR: {len(pending)}")
    for i, s in enumerate(pending, 1): print(f"  {i}. {s}")

    doc = Document(TPL)
    cp = doc.core_properties  # şablonun üst verisi PDF'e taşınmasın
    cp.author = cp.last_modified_by = "Faruk Akbayrak"; cp.title = "Türkçe Video Erişilebilirlik Sistemi: Sonuç Raporu"
    body = doc.element.body
    info_t, sig_t = doc.tables[0]._tbl, doc.tables[1]._tbl
    for el in list(body):
        if el.tag != qn("w:sectPr"): body.remove(el)
    sect = doc.sections[0]
    sect.page_width, sect.page_height = Cm(21), Cm(29.7)
    sect.left_margin = sect.right_margin = sect.top_margin = sect.bottom_margin = Cm(2.5)
    st = doc.styles["Normal"]; st.font.name = FONT; st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    for lv in range(1, 5):
        try: h = doc.styles[f"Heading {lv}"]
        except KeyError:  # şablonda başlık stili yok
            h = doc.styles.add_style(f"Heading {lv}", 1); h.base_style = st
            h.paragraph_format.space_before = Pt(12); h.paragraph_format.space_after = Pt(6)
        h.font.name = FONT; h.font.size = Pt(SIZES[lv])
        h.font.bold = True; h.font.italic = False; h.font.color.rgb = None
        h.element.rPr.rFonts.set(qn("w:eastAsia"), FONT); h.element.rPr.rFonts.set(qn("w:ascii"), FONT); h.element.rPr.rFonts.set(qn("w:hAnsi"), FONT)
    footer_page_number(doc)

    info = {}  # etiket -> değer, ön bilgi tablosu için
    i = 0; mode = None
    while i < len(lines):
        ln = lines[i]; s = ln.strip()
        if not s or s == "---": i += 1; continue
        if s.startswith("> Not (belge hazırlığı"):
            i += 1
            while i < len(lines) and lines[i].startswith(">"): i += 1
            continue
        m = re.match(r"(#{1,4}) (.*)", s)
        if m:
            lv, txt = len(m[1]), m[2]
            if lv == 1:
                para(doc, txt, 14, align=WD_ALIGN_PARAGRAPH.CENTER, bold=True)
            else:
                h = doc.add_paragraph(style=f"Heading {lv - 1 if lv > 2 else 1}"); inline(h, txt, SIZES[lv - 1] if lv > 2 else 13, bold=True)
                h.paragraph_format.keep_with_next = True
            mode = txt
            if txt == "ÖN GENEL BİLGİLER":
                i += 1
                while not lines[i].strip(): i += 1
                rows = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    rows.append(cells(lines[i])); i += 1
                vals = {unicodedata.normalize("NFC", re.sub(r"\*", "", r[0]).upper()): r[1] for r in rows[2:]}
                t = [t for t in doc.tables] or None
                body.insert(len(body) - 1, info_t)
                from docx.table import Table
                T = Table(info_t, doc._body)
                keys = ["PROJENİN KONUSU", "PROJE YÜRÜTÜCÜSÜNÜN ADI", "DANIŞMANIN ADI", "PROJE BAŞLANGIÇ VE BİTİŞ TARİHLERİ"]
                import copy
                T._tbl.append(copy.deepcopy(T.rows[-1]._tr))  # 5. satır: GITHUB DEPOSU
                keys.append("GITHUB DEPOSU")
                for row, k in zip(T.rows, keys): fill(row.cells[1], vals[unicodedata.normalize("NFC", k)])
                lc = T.rows[-1].cells[0]
                for q in lc.paragraphs[1:]: q._element.getparent().remove(q._element)
                fill(lc, "GITHUB DEPOSU")
                for c in T.rows[-1].cells[:1]:
                    for r in c.paragraphs[0].runs: r.bold = True
                doc.add_paragraph()
                continue
            if txt == "Tarih ve İmza":
                pass
            i += 1; continue
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(cells(lines[i])); i += 1
            rows = [r for k, r in enumerate(rows) if k != 1]
            if mode == "Tarih ve İmza":
                from docx.table import Table
                body.insert(len(body) - 1, sig_t)
                T = Table(sig_t, doc._body)
                for c, txt in zip(T.rows[1].cells, rows[1]):
                    p = c.paragraphs[0]
                    for r in list(p.runs): r._element.getparent().remove(r._element)
                    inline(p, txt, 12)
                for row in T.rows:  # imza tablosu başlıktan ve önceki içerikten kopmasın
                    for c in row.cells:
                        for q in c.paragraphs: q.paragraph_format.keep_with_next = True
            else:
                table(doc, rows)
            continue
        m = re.match(r"!\[(.*)\]\((.*)\)\s*$", s)
        if m:
            img = (MD.parent / m[2]).resolve()
            p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            if img.exists():
                pic = p.add_run().add_picture(str(img), width=Cm(16))
                pic._inline.docPr.set("descr", re.sub(r"[`*]", "", m[1]))  # ekran okuyucu için alt metin
            else:
                print("UYARI: şekil dosyası yok:", m[2]); r = p.add_run(f"[[BEKLİYOR: şekil dosyası yok: {m[2]}]]"); r.font.highlight_color = WD_COLOR_INDEX.YELLOW
            para(doc, m[1], 10, align=WD_ALIGN_PARAGRAPH.CENTER, italic=True)
            i += 1; continue
        m = re.match(r"\*(Tablo \d+: .*)\*$", s)
        if m:  # tablo başlığı, şekil altyazısıyla aynı biçimde
            para(doc, m[1], 10, align=WD_ALIGN_PARAGRAPH.CENTER, italic=True)
            i += 1; continue
        m = re.match(r"(\s*)([-*]|\d+\.) (.*)", ln)
        if m:
            num = m[2][0].isdigit()
            item = [m[3]]; i += 1
            while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() and not re.match(r"\s*([-*]|\d+\.) ", lines[i]):
                item.append(lines[i].strip()); i += 1
            p = para(doc, (m[2] if num else "•") + " " + " ".join(item), 12, style=None)
            p.paragraph_format.left_indent = Cm(1 + 0.8 * (len(m[1]) // 2)); p.paragraph_format.space_after = Pt(3)
            if num: p.paragraph_format.first_line_indent = Cm(-0.6)
            continue
        text = s; i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"(#|\||!\[|>|\*\*[A-ZÇĞİÖŞÜ ]+:|\s*([-*]|\d+\.) |---)", lines[i]):
            text += " " + lines[i].strip(); i += 1
        if mode == "Tarih ve İmza" and text.startswith("**Tarih"):
            doc.add_paragraph().paragraph_format.keep_with_next = True
        pp = para(doc, text, 12, style=None)
        if mode == "Tarih ve İmza": pp.paragraph_format.keep_with_next = True
    doc.save(OUT)
    print("Yazıldı:", OUT)
    pdf = OUT.with_suffix(".pdf")
    ps = ("$w=New-Object -ComObject Word.Application;$w.Visible=$false;"
          f"$d=$w.Documents.Open('{OUT}');$d.Fields.Update()|Out-Null;$d.SaveAs2('{pdf}',17);$d.Close($false);$w.Quit()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    print("Yazıldı:", pdf)

if __name__ == "__main__":
    sys.exit(main())
