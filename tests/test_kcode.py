from tvacc.two_stage import code_names, find_codes, harmonize, replace_codes

PEOPLE = {"K1": "orta yaşlı erkek, gri saçlı", "K2": "küçük kız, sarı üstlü", "K3": "kırmızı tişörtlü ve gözlüklü küçük bir çocuk"}


def test_find_codes():
    assert find_codes("K1'in ardından K2'ye bakıyor, K1 güler.") == ["K1", "K2"]
    assert find_codes("OK2 ve K-pop ve K1a yok") == []
    assert find_codes("Adam gülüyor.") == []


def test_harmonize():
    assert harmonize("adam", "ın") == "adamın"
    assert harmonize("kız", "a") == "kıza"
    assert harmonize("polis", "e") == "polise"
    assert harmonize("çocuk", "u") == "çocuğu"
    assert harmonize("kadın", "ın") == "kadının"
    assert harmonize("kişi", "ın") == "kişinin"
    assert harmonize("kişi", "e") == "kişiye"
    assert harmonize("erkek", "in") == "erkeğin"
    assert harmonize("kız", "ye") == "kıza"
    assert harmonize("kişi", "nin") == "kişinin"
    assert harmonize("kişi", "le") == "kişiyle"


def test_replace_codes():
    out = replace_codes("K1 bardaktan içiyor. K2'ye bakan K1'in elinde K9 var.", PEOPLE)
    assert out == "Orta yaşlı erkek bardaktan içiyor. Küçük kıza bakan orta yaşlı erkeğin elinde bir kişi var."
    assert find_codes(out) == []
    assert replace_codes("K3 geliyor", PEOPLE) == "Küçük bir çocuk geliyor"


def test_named():
    people = {"Ayşe": "uzun saçlı kadın", "K1": "Ayşe'nin yanındaki erkek"}
    assert code_names(people) == {"K1": "Ayşe"}
    assert replace_codes("K1'in eşi gelir", people) == "Ayşe'nin eşi gelir"
