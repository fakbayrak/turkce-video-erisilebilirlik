from tvacc.subtitles import build_cues, fmt_time, violations, write_srt


def seg(words, spk=None, t0=0.0, dt=0.4):
    ws, t = [], t0
    for w in words.split():
        ws.append({"word": w, "start": t, "end": t + dt - 0.05, **({"speaker": spk} if spk else {})})
        t += dt
    return {"start": t0, "end": t, "text": words, "words": ws, **({"speaker": spk} if spk else {})}


LONG = ("Bugün hava çok güzel olduğu için dışarı çıkıp biraz yürümek istiyorum, "
        "sonra eve dönüp yemek yapacağım. Akşam arkadaşlarım gelecek ve birlikte film izleyeceğiz.")


def test_rules_long_text():
    cues = build_cues([seg(LONG)])
    v = violations(cues)
    assert len(cues) >= 2
    assert not any(v[k] for k in ("satir>42", "satir>2", "sure>7", "cakisma"))
    assert " ".join(" ".join(c.lines) for c in cues) == LONG  # birebir


def test_line_limits():
    for c in build_cues([seg("Merhaba nasılsın bugün? İyiyim teşekkür ederim sen nasılsın.")]):
        assert all(len(ln) <= 42 for ln in c.lines) and len(c.lines) <= 2


def test_min_duration_and_no_overlap():
    cues = build_cues([seg("Alo.", t0=1.0), seg("Selam.", t0=4.0)])
    assert len(cues) == 2
    assert cues[0].end <= cues[1].start - 0.07
    assert all(c.end - c.start >= 1.0 for c in cues)


def test_reading_speed_extends():
    c = build_cues([seg("Bu oldukça uzun bir cümledir ve hızlı okunur.", dt=0.1)])[0]
    assert len(" ".join(c.lines)) / (c.end - c.start) <= 17.5


def test_speaker_change_dialogue():
    cues = build_cues([seg("Geldin mi?", "SPEAKER_00", 0), seg("Evet geldim.", "SPEAKER_01", 1.2)])
    assert len(cues) == 1
    assert cues[0].lines == ["- Geldin mi?", "- Evet geldim."]
    assert "SPEAKER" not in cues[0].text


def test_no_speaker_no_change():
    cues = build_cues([seg("Geldin mi?"), seg("Evet geldim.", t0=1.2)])
    assert not any(ln.startswith("- ") for c in cues for ln in c.lines)


def test_missing_word_times_interpolated():
    s = seg("bir iki üç dört")
    s["words"][1].pop("start")
    s["words"][1].pop("end")
    cues = build_cues([s])
    assert "iki" in cues[0].text


def test_sound_events():
    segs = [seg("Merhaba.", t0=0.0), seg("Hoşça kal.", t0=10.0)]
    cues = build_cues(segs, [{"start": 5, "end": 6.5, "label": "gülme", "score": 0.9},
                             {"start": 10.0, "end": 11, "label": "alkış", "score": 0.8}])
    texts = [c.text for c in cues]
    assert "[gülme]" in texts
    assert any(t.startswith("[alkış] ") for t in texts)
    assert all(a.end <= b.start for a, b in zip(cues, cues[1:]))


def test_time_format_and_write(tmp_path):
    assert fmt_time(1.0) == "00:00:01,000"
    assert fmt_time(3723.5) == "01:02:03,500"
    p = tmp_path / "a.srt"
    write_srt(build_cues([seg("Alo.")]), p)
    assert p.read_text(encoding="utf-8").startswith("1\n00:00:00,000 --> ")


def test_misaligned_long_word_is_capped():
    s = seg("Bekle lan!", t0=10.0)
    s["words"][-1]["end"] = 14.0  # WhisperX hizalama hatası: tek kelime 3,6 sn
    (c,) = build_cues([s])
    assert c.end - c.start < 2.0


def test_long_sound_event_card_capped_at_7s():
    cues = build_cues([seg("Alo.", t0=0.0)], sound_events=[{"start": 5.0, "end": 20.0, "label": "müzik", "score": 0.6}])
    music = [c for c in cues if c.lines == ["[müzik]"]]
    assert music and music[0].end - music[0].start <= 7.0
