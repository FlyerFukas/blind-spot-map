"""Düğümlerin paylaştığı durum. İçinde yalnız düz veri var (sözlük, liste, yazı), LangGraph onu saklayabilsin diye."""
from dataclasses import dataclass
from typing import TypedDict

from .model import Model
from .olcum import Olcum
from .vt import Kapsam, Vt


class Durum(TypedDict, total=False):
    no: str                  # sorunun numarası (sınavda sorunun kendi numarası)
    kosu: str                # bu çalıştırmanın tek seferlik adı, onay buna verilir
    soru: str
    alanlar: list[dict]      # istenen alanlar (bicim.Alan), boşsa cevabın alanlarını sorgu belirler
    # yönlendirici
    yol: str
    konular: list[str]
    ulkeler: list[str]
    yol_nedeni: str
    grafik_istendi: bool     # çizemiyoruz, sayılar yazıyla verilir ve bu söylenir
    # veri denetçisi
    denetlendi: bool
    uyarilar: list[dict]
    notlar: list[str]             # gözlem ayı ve tazelik
    denetim_sorgulari: list[dict]
    uyari_adaylari: list[dict]    # hazir.veri_uyarisi satırları, cevabı etkileyenler sonra seçilir
    uyari_sorgusu: str
    dikkat: list[str]             # cevabı doğrudan etkileyen uyarılar, metinde ayrı söylenir
    temizlik: list[str]           # bunlardan temizlikten gelenler: satır zaten elenmiş ya da düzeltilmiş
    soylenemez: str               # doluysa veri bu soruyu cevaplayamaz, SQL ajanı atlanır
    soylenemez_aciklama: str
    # SQL ya da belge ajanı
    sonuc: dict              # bicim.AjanSonucu
    # yazar ve eleştirmen
    taslak: str
    yanlis_varsayim: str
    elestiri: str            # boşsa itiraz yok
    tur: int                 # eleştirmen kaç kez baktı
    # çıkış
    cevap: dict | None       # bicim.Cevap
    onay: str                # "evet" ya da "hayır". Yayın buna değil onay defterine bakar
    yayinlandi: bool


@dataclass
class Ortam:
    """Düğümlere verilen araçlar. Duruma girmez, saklanmaz."""
    model: Model
    olcum: Olcum
    ayar: dict
    vt: Vt
    kapsam: Kapsam | None = None      # denetçi bulur, SQL ajanı kullanır
