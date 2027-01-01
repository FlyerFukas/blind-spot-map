# Ajan ekibi (deneysel, 40 soruda 10 doğru)

[Haritaya dön](../README.tr.md) · [English](README.md)

`ajanlar/` içinde, veritabanına Türkçe sorulan soruları cevaplayan küçük bir ajan ekibi var. **İlk sınavını geçemedi: 40 sorudan 10'unu bildi.** Bir deneme olarak bak. Harita onu kullanmaz.

```mermaid
flowchart TD
    Q["Sorun"] --> R["Yönlendirici<br/>veride mi, belgede mi?"]
    R --> V["Veri denetçisi<br/>ne kadar eski, nerede yok?"]
    V -- veri --> S["SQL ajanı<br/>tek okuma sorgusu, kod denetler"]
    V -- belge --> B["Belge ajanı<br/>dayandığı cümleyi gösterir"]
    V -- "veri söyleyemez" --> N["Bunu söyler"]
    S --> Y["Yazar"]
    B --> Y
    N --> Y
    Y --> E["Eleştirmen<br/>cevabı kanıtla karşılaştırır"]
    E -- "düzelt, en çok iki tur" --> Y
    E --> H{"Onaylıyor musun?"}
    H -- evet --> O["Çıktı dosyasına yazılır"]
    H -- hayır --> X["Yazılmaz"]
```

[LangGraph](https://github.com/langchain-ai/langgraph) ile kuruldu, modeller [Ollama](https://ollama.com/) ile kendi bilgisayarında çalışır. Soru dışarı gitmez, API anahtarı gerekmez.

## Ne kadar doğru?

Ekip, yayımlanmayan ayrı bir soru takımıyla sınanıyor. Sorular açık olsa ekip onlara göre ayarlanabilirdi. İlk sınav, 31 Aralık 2026:

| Sorular | Doğru | Geçme sınırı |
|---|---|---|
| Cevabı veride olan | 4/20 | 17 |
| Verinin cevaplayamayacağı | 4/10 | 9 |
| Bilerek bozulmuş veri | 2/10 | 9 |

Yalnız Windows'ta denendi.

Model küçük, yanlış şeyi sayan bir sorgu yazabilir. Her cevabın altındaki notu ve kaynağı oku, sayıyı kullanmadan önce kontrol et.

## Kurulum

Python 3.11 ya da üstü, Ollama ve kurulmuş veritabanı gerekir ([kurulum](../belgeler/4-kurulum.md), 6. adım). PowerShell'de:

```
cd ajanlar
python -m venv .venv-ajan
.venv-ajan\Scripts\python -m pip install -r requirements.txt -c requirements-kilit.txt
ollama pull qwen3.5:4b
.\sor.bat "Turkana'da en son su kaydı ne zaman?"
```

Modelin adı `ajanlar/ayar.toml` içinde. Veritabanı kurulu değilse veri soruları nedenini yazıp durur.

**Belge soruları**, metinleri kendin ekleyene kadar kapalıdır. `ajanlar/belge/izinler.txt` her kılavuzun adresini, iznini ve dosya biçimini yazar. Ekledikten sonra `ollama pull bge-m3` ve `.venv-ajan\Scripts\python belge_dizini_kur.py` çalıştırılır.
