"""Belge metinleri depoda yok: o halde belge sorusu uydurma cevap vermez, hazır olmadığını söyler. Metin eklenmişse atlanır."""
import pytest
from conftest import SahteModel, SahteVt, yol

from ekip import akis, belge


@pytest.mark.skipif(bool(belge.metinler()), reason="belge metni eklenmiş")
def test_metin_yokken_belge_ajani_hazir_degil_der():
    assert not belge.belge_ara("Kuraklık nedir?").hazir
    son = {}
    akis.soru_sor("Hidrolojik kuraklık nedir?", lambda t: son.update(t["cevap"]) or "hayır", model=lambda o: SahteModel(o, {"yonlendirici": [yol("belge")]}), vt=SahteVt())
    assert "hazır değil" in son["cevap"] and not son["sorgular"] and not son["kaynaklar"]
