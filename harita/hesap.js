/* Sayım: bir su noktası kaydının hali, seçilen tazelik sınırına göre. Sayfadan bağımsız, test/test_yayin.py de bunu çalıştırır. */
export const KRIZ = 3

// sinir: [taze başlangıcı, eski başlangıcı], ozet.json'dan. Tarihler YYYY-AA-GG olduğu için yazı olarak kıyaslanır.
export const hal = (s, [taze, eski]) => !s.kayit ? 'yok' : !s.en_yeni ? 'tarihsiz' : s.en_yeni >= taze ? 'taze' : s.en_yeni >= eski ? 'eski' : 'cok_eski'

const yeni = su => Object.values(su).map(s => s.en_yeni || '').sort().at(-1)
export const bak = (k, mod) => mod === 'w' ? k.su.wpdx : { kayit: Object.values(k.su).reduce((t, s) => t + s.kayit, 0), en_yeni: yeni(k.su) }

// Taze görünen bölgenin taze kayıtlarının hepsi toplu kaydedilmişse doğru. tek_en_yeni yalnız en_yeni'den farklıysa yazılır.
export const yalnizToplu = (k, sinir) => !!k.tek_en_yeni && hal(bak(k, 'h'), sinir) === 'taze' && (k.tek_en_yeni === 'yok' || k.tek_en_yeni < sinir[0])

// Ekranda nüfus: iki anlamlı basamağa, on milyondan büyükse milyona yuvarlanır. 123.456 -> "120 bin" / "120,000". 100'den azı ve sıfırı sayfa kendi cümlesiyle yazar.
export function yuvarla(n, dil) {
  const adim = Math.max(10, n >= 1e7 ? 1e6 : 10 ** (Math.floor(Math.log10(n)) - 1)), y = Math.round(n / adim) * adim, tr = dil === 'tr', yaz = x => x.toLocaleString(tr ? 'tr-TR' : 'en-GB', { maximumFractionDigits: 1 })
  return y >= 1e6 ? `${yaz(y / 1e6)} ${tr ? 'milyon' : 'million'}` : tr && y >= 1e4 ? `${yaz(y / 1e3)} bin` : yaz(y)
}

/* Ülke başına sayılar. w ve h: önce krizdeki (k), sonra krizin altındaki (n) bölgeler, hallere göre. */
export function say(karneler, sinir) {
  const c = {}, art = (o, a, n = 1) => { o[a] = (o[a] || 0) + n }
  for (const k of Object.values(karneler)) {
    const u = c[k.ulke] ??= { bolge: 0, kriz: 0, yardim: 0, toplu: 0, otesi_bolge: 0, otesi_kuyu: 0, w: { k: {}, n: {} }, h: { k: {}, n: {} } }, satir = k.aclik.duzey >= KRIZ ? 'k' : 'n'
    u.bolge++; if (k.aclik.yardim_dahil) u.yardim++
    for (const m of ['w', 'h']) art(u[m][satir], hal(bak(k, m), sinir))
    if (satir === 'n') continue
    u.kriz++; if (yalnizToplu(k, sinir)) u.toplu++
    if (k.sinir_otesi) { u.otesi_bolge++; u.otesi_kuyu += k.sinir_otesi.kuyu }
  }
  return c
}
