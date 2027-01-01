"""Bütün kaynakları indirir: ham dosyayı ve yanına künyesini yazar. Gelecek ay aynı komut yeniden çalıştırılır.

  python -X utf8 kod/indir/indir.py                 hepsi. ayar/bekleyen.toml yoksa (açık depo) iklim istenmez
  python -X utf8 kod/indir/indir.py wpdx fews_aclik yalnız bunlar
  python -X utf8 kod/indir/indir.py wfp KEN         yalnız bu ülke (kodlar ayar/ulkeler.toml içinde)
  python -X utf8 kod/indir/indir.py --azalsa-da     satır sayısı yarıdan çok düşse de kabul et

Bir indirme başarısızsa eski dosya yerinde kalır, ötekiler sürer, sonunda çıkış kodu 1 olur.
İşler aynı anda yürür. Aynı sunucuya kaç istek gideceği ayar/kaynaklar.toml içinde."""
import argparse, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed

import kaynaklar, ortak


def isler(secilen, ulkeler):
    """(indirici, ülke) çiftleri. Ülkede olmayan kaynak atlanır: ya 'yok' diye yazılıdır ya da adresi girilmemiştir."""
    ozel = {a for u in ortak.ULKELER.values() for a in u.get("adres", {})}
    tek = [f for f in kaynaklar.TUM if f.__name__ in secilen and ortak.KAYNAK[f.__name__].get("tek_dosya")]   # bütün dünya tek dosya, bir kez istenir
    return [(f, "hep") for f in tek] + [(f, u) for f in kaynaklar.TUM if f.__name__ in secilen and f not in tek for u, b in ortak.ULKELER.items()
            if u in ulkeler and f.__name__ not in b.get("yok", {}) and (f.__name__ not in ozel or f.__name__ in b.get("adres", {}))]


def main():
    adlar = [f.__name__ for f in kaynaklar.TUM]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("secim", nargs="*", help="kaynak ya da ülke kodu: " + " ".join([*adlar, *ortak.ULKELER])); p.add_argument("--azalsa-da", action="store_true"); a = p.parse_args()
    if yanlis := set(a.secim) - set(adlar) - set(ortak.ULKELER): p.error(f"böyle bir kaynak ya da ülke yok: {', '.join(sorted(yanlis))}. Olanlar: {' '.join([*adlar, *ortak.ULKELER])}")
    hepsi = adlar if ortak.TAM else [x for x in adlar if x != "iklim"]
    ortak.azalma_kabul = a.azalsa_da; liste = isler(set(a.secim) & set(adlar) or hepsi, set(a.secim) & set(ortak.ULKELER) or ortak.ULKELER); bas = time.time(); hatalar = []; dosya = 0
    if not liste: p.error("bu ülkede bu kaynak yok (ayar/ulkeler.toml)")
    with ThreadPoolExecutor(len(liste)) as havuz:
        for g in as_completed(gelecek := {havuz.submit(f, u): (f.__name__, u) for f, u in liste}):
            ad, ulke = gelecek[g]
            try:
                for s in g.result():
                    dosya += 1; print(f"[{time.time() - bas:4.0f} sn] {ad:11}{ulke}  {s['satir']:>7} satır  en yeni {s['en_yeni'] or '-':10}  {'yenilendi' if s['degisti'] else 'aynı':9}  {s['yol']}", flush=True)
            except Exception as e:
                hatalar.append(f"{ad} {ulke}: {type(e).__name__}: {e}"); print(f"[{time.time() - bas:4.0f} sn] {ad:11}{ulke}  HATA, eski dosya yerinde  {str(e)[:300]}", flush=True)
    print(f"\n{dosya} dosya sağlam, {len(hatalar)} indirme başarısız, {time.time() - bas:.0f} sn"); [print("  ", h) for h in hatalar]
    return bool(hatalar)


if __name__ == "__main__": sys.exit(main())
