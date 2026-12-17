"""#27 SRL hakem tartışması: iki agent (claude, antigravity) uzlaşana kadar tur atar. SİSTEM Python'u, proje kökünden:
  python scripts/srl_hakem.py hazirla        -> srl_hakem/gorev_tur1.json
  python scripts/srl_hakem.py tur 1          -> tur1_claude.json + tur1_antigravity.json okunur; uzlasi.json, gorev_tur2.json
  python scripts/srl_hakem.py sonuc          -> srl_karar.xlsx'e işler, doğruluk özetini basar ve srl_hakem/sonuc.json yazar
Uzlaşı = iki hakemin "karar" değeri aynı (düzeltme metni karşılaştırılmaz; doğruluk hesabı yalnız kararı kullanır)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

D = Path("data/annotations/srl_hakem")
KARAR = Path("data/annotations/srl_karar.json")
HAKEMLER = ("claude", "antigravity")
SECENEK = {"karar": ("A", "B", "ikisi de", "hiçbiri"), "kontrol": ("evet", "hayır")}
MAX_TUR = 3
AD = {"yuklem": "yüklem", "ozne": "özne", "nesne": "nesne", "alici": "alıcı", "arac": "araç", "yer": "yer", "zaman": "zaman"}


def ozet(f):
    if not f:
        return "(bu yüklemi hiç çıkarmamış)"
    return " · ".join(f"{AD[k]}: {f[k]}" for k in AD if f.get(k)) + (" · OLUMSUZ" if f.get("olumsuz") else "")


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def save(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def maddeler(rows: list[dict]) -> list[dict]:
    """srl_karar.json -> hakem maddeleri (A/B kör; hangi LLM olduğu yazılmaz). Sıra srl_karar.xlsx ile aynı."""
    out, k, c = [], 0, 0
    for r in rows:
        if r["fark"]:
            k += 1
            a, b = (r["deepseek"], r["claude"]) if r["a_deepseek"] else (r["claude"], r["deepseek"])
            out.append({"id": f"K{k:02d}", "tip": "karar", "no": r["no"], "cumle": r["cumle"], "A": ozet(a), "B": ozet(b),
                        "fark": ", ".join(AD.get(x, x) for x in r["fark"])})
    for r in rows:
        if r.get("kontrol"):
            c += 1
            out.append({"id": f"D{c:02d}", "tip": "kontrol", "no": r["no"], "cumle": r["cumle"], "etiket": ozet(r["deepseek"])})
    return out


def oku_tur(n: int, ids: set[str]) -> dict[str, dict[str, dict]]:
    """{hakem: {id: karar_kaydı}}; eksik/geçersiz madde varsa durur (sessiz boşluk uzlaşı sayılmasın)."""
    gorev = {m["id"]: m for m in load(D / f"gorev_tur{n}.json")}
    out = {}
    for h in HAKEMLER:
        p = D / f"tur{n}_{h}.json"
        if not p.exists():
            sys.exit(f"Eksik: {p}")
        kayit = {k["id"]: k for k in load(p)["kararlar"]}
        hata = [i for i in ids if i not in kayit or kayit[i].get("karar") not in SECENEK[gorev[i]["tip"]]]
        if hata:
            sys.exit(f"{p}: eksik ya da geçersiz karar: {hata}")
        out[h] = kayit
    return out


def tur(n: int) -> None:
    gorev = load(D / f"gorev_tur{n}.json")
    ids = {m["id"] for m in gorev}
    k = oku_tur(n, ids)
    uz = load(D / "uzlasi.json") if (D / "uzlasi.json").exists() else {}
    kalan = []
    for m in gorev:
        a, b = k["claude"][m["id"]], k["antigravity"][m["id"]]
        if a["karar"] == b["karar"]:
            uz[m["id"]] = {"karar": a["karar"], "tur": n, "claude": a, "antigravity": b}
        elif n >= MAX_TUR:
            uz[m["id"]] = {"karar": "uzlaşmadı", "tur": n, "claude": a, "antigravity": b}
        else:
            kalan.append({**{x: m[x] for x in m if x != "onceki"}, "onceki": {"claude": a, "antigravity": b}})
    save(D / "uzlasi.json", uz)
    if kalan:
        save(D / f"gorev_tur{n + 1}.json", kalan)
    uzlasmadi = sum(v["karar"] == "uzlaşmadı" and v["tur"] == n for v in uz.values())
    print(f"tur {n}: madde={len(gorev)} uzlaşan={len(gorev) - len(kalan) - uzlasmadi} uzlaşmadı={uzlasmadi} ayrışan={len(kalan)}"
          + (f" -> gorev_tur{n + 1}.json" if kalan else " (tartışma bitti: python scripts/srl_hakem.py sonuc)"))


def dogruluk(rows: list[dict], uz: dict) -> dict:
    """Çerçeve düzeyi: uyuşan çerçevelerde birlikte yanılma oranı Kontrol örnekleminden kestirilir."""
    ms = maddeler(rows)
    kar = [(m, r) for m, r in zip([m for m in ms if m["tip"] == "karar"], [r for r in rows if r["fark"]])]
    dogru = {"deepseek": 0.0, "claude": 0.0}
    karar_sayisi = 0
    for m, r in kar:
        v = uz.get(m["id"], {}).get("karar")
        if v in (None, "uzlaşmadı"):
            continue
        karar_sayisi += 1
        ds_a = r["a_deepseek"]
        dogru["deepseek"] += v == "ikisi de" or (v == "A") == ds_a and v in ("A", "B")
        dogru["claude"] += v == "ikisi de" or (v == "B") == ds_a and v in ("A", "B")
    kon = [uz.get(m["id"], {}).get("karar") for m in ms if m["tip"] == "kontrol"]
    kon = [v for v in kon if v in ("evet", "hayır")]
    birlikte_yanilma = kon.count("hayır") / len(kon) if kon else None
    n_uy = sum(1 for r in rows if not r["fark"])
    toplam = n_uy + karar_sayisi
    out = {"cerceve_cifti": len(rows), "uyusan": n_uy, "karar_verilen_ayrisan": karar_sayisi, "kontrol_n": len(kon),
           "birlikte_yanilma": birlikte_yanilma}
    if birlikte_yanilma is not None:
        for llm in dogru:
            out[f"{llm}_dogruluk"] = (n_uy * (1 - birlikte_yanilma) + dogru[llm]) / toplam
    return out


def sonuc() -> None:
    import openpyxl
    rows, uz = load(KARAR), load(D / "uzlasi.json")
    ms = maddeler(rows)
    wb = openpyxl.load_workbook("data/annotations/srl_karar.xlsx")
    for ws, tip, col in ((wb["Karar"], "karar", 6), (wb["Kontrol"], "kontrol", 4)):
        for row, m in zip(ws.iter_rows(min_row=2), [m for m in ms if m["tip"] == tip]):
            assert row[0].value == m["no"], (m["id"], row[0].value)  # xlsx sırası maddelerle aynı olmalı
            v = uz.get(m["id"], {})
            if v.get("karar") and v["karar"] != "uzlaşmadı":
                row[col - 1].value = v["karar"]
                fix = v["claude"].get("dogrusu") or v["antigravity"].get("dogrusu")
                if fix:
                    row[col].value = fix
            row[col + 1].value = f"{m['id']} hakem: {v.get('karar', 'karar yok')} (tur {v.get('tur', '-')})"
    wb.save("data/annotations/srl_karar.xlsx")
    s = dogruluk(rows, uz)
    save(D / "sonuc.json", s)
    print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "hazirla":
        save(D / "gorev_tur1.json", maddeler(load(KARAR)))
        print("gorev_tur1.json:", len(load(D / "gorev_tur1.json")), "madde")
    elif cmd == "tur":
        tur(int(sys.argv[2]))
    elif cmd == "sonuc":
        sonuc()
    else:
        sys.exit(__doc__)
