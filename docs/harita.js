import { KRIZ, hal, say, yuvarla } from './hesap.js'

/* Üç parça: takvim (772 nokta, en yeni kaydın yılında), harita + liste, bölge karnesi.
   Metin sayfada gömülü (metin.toml), sayı veri dosyalarından. Su için yalnız WPdx'e bakılır. */
const $ = s => document.querySelector(s), $$ = s => document.querySelectorAll(s)
const M = JSON.parse($('#metin').textContent), dil = document.documentElement.lang
const sakin = matchMedia('(prefers-reduced-motion:reduce)').matches, dar = matchMedia('(max-width:759px)')
const gun = t => { const [y, a, g] = t.split('-'); return `${+g} ${M.aylar[a - 1]} ${y}` }
const ay = t => gun(t).replace(/^\d+ /, '')
const sayi = n => n.toLocaleString(dil === 'tr' ? 'tr-TR' : 'en-GB')
const kacis = s => String(s).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`)
const isaret = h => `<svg class="im" viewBox="-7 -7 14 14" aria-hidden="true"><use href="#i-${h}"/></svg>`

const al = ad => fetch(new URL(`veri/${ad}.json`, import.meta.url)).then(r => { if (!r.ok) throw Error(ad); return r.json() })
const hataGoster = h => { $('#grafik').innerHTML = `<p class="hata">${M.metin.acilamadi}</p>`; throw h }
const [ozet, karneler] = await Promise.all([al('ozet'), al('karneler')]).catch(hataGoster)
const HEPSI = Object.entries(karneler).map(([no, k]) => ({ no, k, ulke: k.ulke, grup: k.aclik.duzey >= KRIZ ? 'k' : 'n', gun: k.su.wpdx.en_yeni || '', ara: sade(`${k.ad} ${k.ust || ''}`) }))
const krizde = HEPSI.filter(b => b.grup === 'k')

let yil = ozet.varsayilan, ulke = null, grup = 'k', suz = null, secili = null, sayim, donus = null
function sade(s) { return s.toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ı/g, 'i') }

/* Kuraklığın 12 ayı: ozet.kuraklik.ay son aydır. 2026-09 -> Ekim 2025, Eylül 2026 */
const kuSon = ozet.kuraklik.ay, kuBas = (() => { const [y, a] = kuSon.split('-').map(Number); return a === 12 ? `${y}-01` : `${y - 1}-${String(a + 1).padStart(2, '0')}` })()
const yilDeger = () => ({ kbas: ay(kuBas + '-01'), kson: ay(kuSon + '-01'), nufus_yil: String(ozet.nufus?.yil ?? ''), yil, yil2: yil + ozet.cok_eski_farki, yil_ad: dil === 'tr' ? 'yıl' : yil === 1 ? 'year' : 'years', son_yil: dil === 'tr' ? `son ${yil} yıl` : yil === 1 ? 'last year' : `last ${yil} years` })
function t(ad, d = {}) {
  const h = { ...yilDeger(), ...d }
  return ((d.n === 1 && M.metin[ad + '_1']) || M.metin[ad]).replace(/\{(\w+)\}/g, (x, a) => a in h ? (typeof h[a] === 'number' ? sayi(h[a]) : h[a]) : x)
}
const sinirlar = () => ozet.sinirlar[yil], halBul = k => hal(k.su.wpdx, sinirlar())
const topla = (g, h, u = ulke) => (u ? [sayim[u]] : Object.values(sayim)).reduce((a, x) => a + (h ? x.w[g][h] || 0 : Object.values(x.w[g]).reduce((p, q) => p + q, 0)), 0)
const HAL = ['taze', 'eski', 'cok_eski', 'yok', 'tarihsiz']
const gorunenHal = (g, u) => HAL.filter(h => h !== 'tarihsiz' || topla(g, h, u))   // tarihsiz kayıt ayrı durur, hiç yoksa yazılmaz

/* ---------- Takvim ---------- */
const NS = 'http://www.w3.org/2000/svg', yap = (ad, o = {}, ic = '') => { const e = document.createElementNS(NS, ad); for (const a in o) e.setAttribute(a, o[a]); e.innerHTML = ic; return e }
// Sütun takvim yılı, 0 ölçü gününün yılı. Şeridin sınırı gününe göre konur, yani ölçü günü yıl ortasına gelse de doğru yerde durur.
const olcu = ozet.olcu_gunu, kacinci = g => olcu.slice(0, 4) - g.slice(0, 4)
const seritBoyu = () => { const g = sinirlar()[0], y = +g.slice(0, 4); return +olcu.slice(0, 4) + 1 - y - (new Date(g) - new Date(y + '-01-01')) / 31557600000 }
const grafik = $('#grafik'), noktalar = new Map()
let cizim
function takvimKur() {
  const kol = {}; for (const b of krizde) (b.gun ? (kol[kacinci(b.gun)] ??= []) : (kol.yok ??= [])).push(b)
  for (const k in kol) kol[k].sort((a, b) => a.gun < b.gun ? 1 : a.gun > b.gun ? -1 : a.ulke < b.ulke ? -1 : a.ulke > b.ulke ? 1 : 0)
  const son = Math.max(...Object.keys(kol).filter(k => k !== 'yok'))
  grafik.innerHTML = `<h2 class="gizli">${M.metin.grafik}</h2>`
  const svg = yap('svg', { role: 'img' }), ayrac = yap('path', { class: 'ayrac' }), yillar = yap('g', { class: 'yil' }), adetler = yap('g', { class: 'adet', 'aria-hidden': 'true' }), dolu = yap('g', { class: 'dolu' })
  for (let i = 0; i <= son; i++) { yillar.append(yap('text', {}, olcu.slice(0, 4) - i)); adetler.append(yap('text', {}, kol[i]?.length || '')) }
  let sira = 0
  for (const b of Object.values(kol).flat()) {
    const u = yap('use', { 'data-no': b.no }); noktalar.set(b.no, u); dolu.append(u)
    const kesir = x => x - Math.floor(x), n = sira++
    u.style.cssText = `--dx:${((kesir(n * .618 + .17) - .5) * 260).toFixed(0)}px;--dy:${((kesir(n * .414 + .4) - .5) * 200).toFixed(0)}px;--g:${(b.gun ? kacinci(b.gun) * 45 : 200 + n % 40 * 8)}ms`
  }
  const yazi = document.createElement('div'); yazi.className = 'yazilar'; yazi.innerHTML = '<p class="y-yok"></p><p class="y-eski"></p><p class="y-taze"></p>'
  svg.append(yap('line', { class: 'taban' }), ayrac, yillar, dolu, adetler); grafik.append(yazi, svg)
  cizim = { kol, son, svg, ayrac, yillar: [...yillar.children], adetler: [...adetler.children], taban: svg.querySelector('.taban'), yazi: [...yazi.children] }
  if (!sakin) { grafik.classList.add('ilk'); setTimeout(() => grafik.classList.remove('ilk'), 2600) }
  let w = 0; new ResizeObserver(e => { const y = Math.round(e[0].contentRect.width); if (y !== w) { w = y; takvimDiz(y) } }).observe(grafik)
}
const koy = (no, x, y, o) => { const s = noktalar.get(no).style; s.setProperty('--x', x.toFixed(1) + 'px'); s.setProperty('--y', y.toFixed(1) + 'px'); s.setProperty('--o', o) }
const nitelik = (e, o) => { for (const a in o) e.setAttribute(a, o[a]) }
function takvimDiz(W = grafik.clientWidth) {
  if (!W) return   // sayfa daha yerleşmedi, ResizeObserver genişlik gelince yeniden çağırır
  const { kol, son, svg, ayrac, yillar, adetler, taban, yazi } = cizim, n = son + 1, yokN = kol.yok?.length || 0
  const buyuk = parseFloat(getComputedStyle(document.documentElement).fontSize) * .0625, dikey = W < 900 * buyuk; let H   // buyuk: okurun tarayıcıda seçtiği yazı boyu
  if (dikey) {   // telefon ve tablet: yıllar aşağı iner, en yeni yıl en üstte
    const p = 11.6, sol = 46, kac = Math.floor((W - sol - 30) / p), ust = 34 * buyuk, serN = Math.min(Math.round(seritBoyu()), n); let y = ust; const yer = []
    for (let i = 0; i < n; i++) { if (i === serN) y += 44 * buyuk; const s = kol[i] || [], boy = Math.max(25, Math.ceil(s.length / kac) * p + 9); yer.push([y, boy]); s.forEach((b, j) => koy(b.no, sol + p / 2 + j % kac * p, y + boy / 2 + (Math.floor(j / kac) - (Math.ceil(s.length / kac) - 1) / 2) * p, .84)); y += boy }
    yillar.forEach((e, i) => nitelik(e, { x: 0, y: yer[i][0] + yer[i][1] / 2 + 5, 'text-anchor': 'start' }))
    adetler.forEach((e, i) => { nitelik(e, { x: sol + Math.min(kol[i]?.length || 0, kac) * p + 6, y: yer[i][0] + yer[i][1] / 2 + 5, 'text-anchor': 'start' }) })
    const bant = yer[serN - 1], boy = bant[0] + bant[1] - ust
    ayrac.setAttribute('visibility', 'hidden')
    const eskiY = ust + boy; taban.setAttribute('visibility', 'hidden')
    const yokUst = y + 46 * buyuk, k2 = Math.floor(W / p); (kol.yok || []).forEach((b, j) => koy(b.no, p / 2 + j % k2 * p, yokUst + p / 2 + Math.floor(j / k2) * p, .84))
    H = yokUst + Math.ceil(yokN / k2) * p + 6
    yazi[2].style.cssText = 'left:0;top:2px'; yazi[0].style.cssText = `left:0;top:${y + 14}px`
    yazi[1].style.cssText = `left:0;top:${eskiY + 9}px`
  } else {
    const yokW = W * .235, x0 = yokW + W * .035, cw = (W - x0) / n, ust = 44 * buyuk, p = Math.min(14, Math.max(10.5, W / 94)), k2 = Math.floor(yokW / p), ks = Math.max(1, Math.floor((cw - 6) / p))
    const enCok = Math.max(Math.ceil(yokN / k2), ...Object.entries(kol).filter(([k]) => k !== 'yok').map(([, s]) => Math.ceil(s.length / ks))), alt = ust + Math.max(330, enCok * p + 24); H = alt + 34
    for (let i = 0; i < n; i++) { const x = W - (i + .5) * cw; (kol[i] || []).forEach((b, j) => koy(b.no, x + (j % ks - (ks - 1) / 2) * p, alt - p / 2 - 5 - Math.floor(j / ks) * p, p / 14)); nitelik(yillar[i], { x, y: alt + 23, 'text-anchor': 'middle' }); nitelik(adetler[i], { x, y: alt - 5 - Math.ceil((kol[i]?.length || 0) / ks) * p - 7, 'text-anchor': 'middle' }) }
    ;(kol.yok || []).forEach((b, j) => koy(b.no, p / 2 + j % k2 * p, alt - p / 2 - 5 - Math.floor(j / k2) * p, p / 14))
    // Son yıllar boş alan olarak kalır: üstünde ayraç ve yazı. Ayraç yakındaki sütunların sayısına değmeyecek yükseklikte.
    const bw = Math.min(seritBoyu(), n) * cw, ay = alt - Math.ceil(Math.max(0, ...[0, 1, 2, 3, 4].map(i => kol[i]?.length || 0)) / ks) * p - 46 * buyuk
    nitelik(ayrac, { d: `M${W - bw + 4} ${ay + 9}V${ay}H${W}V${ay + 9}` }); ayrac.removeAttribute('visibility')
    taban.removeAttribute('visibility'); nitelik(taban, { x1: 0, x2: W, y1: alt, y2: alt })
    yazi[0].style.cssText = 'left:0;top:0'; yazi[1].style.cssText = `left:${x0}px;top:0`; yazi[2].style.cssText = `right:0;top:${ay - 6}px;transform:translateY(-100%);text-align:right`
  }
  yillar.forEach((e, i) => e.classList.toggle('son', i < Math.round(seritBoyu())))
  nitelik(svg, { width: W, height: H, viewBox: `0 0 ${W} ${H}` })
}
function takvimYaz() {
  const s = Object.fromEntries(HAL.map(h => [h, topla('k', h, null)])), eski = s.eski + s.cok_eski, kriz = krizde.length
  $('#manset').innerHTML = t(s.taze ? 'manset_var' : 'manset_yok', { kriz, n: s.taze })
  cizim.yazi[0].innerHTML = t('g_yok', { n: s.yok }) + (s.tarihsiz ? '<br>' + t('g_tarihsiz', { n: s.tarihsiz }) : ''); cizim.yazi[1].innerHTML = t('g_eski', { n: eski }); cizim.yazi[2].innerHTML = t('g_taze', { n: s.taze })
  cizim.svg.setAttribute('aria-label', t('grafik_ozet', { kriz, yok: s.yok, eski, taze: s.taze }))
  for (const b of krizde) noktalar.get(b.no).setAttribute('href', '#i-' + halBul(b.k))
  $('#grafik-isaret').innerHTML = gorunenHal('k', null).map(h => `<li>${isaret(h)}${t('l_' + h)}: <b>${sayi(s[h])}</b></li>`).join('')
  // Yazılı karşılık
  const y = [...Array(cizim.son + 1).keys()].map(i => [olcu.slice(0, 4) - i, cizim.kol[i]?.length || 0])
  $('#tablolar').innerHTML = `<table><caption>${M.metin.tablo_hal}</caption><thead><tr><td></td>${HAL.map(h => gorunenHal('k', null).includes(h) || gorunenHal('n', null).includes(h) ? `<th scope="col">${t('l_' + h)}</th>` : '').join('')}<th scope="col">${M.metin.t_toplam}</th></tr></thead><tbody>${['k', 'n'].map(g => `<tr><th scope="row">${M.metin[g === 'k' ? 'satir_kriz' : 'satir_alti']}</th>${HAL.map(h => gorunenHal('k', null).includes(h) || gorunenHal('n', null).includes(h) ? `<td>${sayi(topla(g, h, null))}</td>` : '').join('')}<td>${sayi(topla(g, null, null))}</td></tr>`).join('')}</tbody></table>
    <table class="yil-tablo"><caption>${M.metin.tablo_yil}</caption><thead><tr><th scope="col">${M.metin.t_yil}</th><th scope="col">${M.metin.t_bolge}</th></tr></thead><tbody>${y.map(([a, n]) => `<tr><th scope="row">${a}</th><td>${sayi(n)}</td></tr>`).join('')}<tr><th scope="row">${M.metin.l_yok}</th><td>${sayi(s.yok)}</td></tr>${s.tarihsiz ? `<tr><th scope="row">${M.metin.l_tarihsiz}</th><td>${sayi(s.tarihsiz)}</td></tr>` : ''}</tbody></table>`
}

/* ---------- Üçü bir arada: açlık krizde, son 12 ay ağır kurak, WPdx'te hiç kayıt yok ---------- */
const agir = b => b.grup === 'k' && b.k.kurak != null && b.k.kurak <= ozet.kuraklik.agir, uclu = b => agir(b) && !b.k.su.wpdx.kayit
const kisiler = l => l.reduce((a, b) => a + (b.k.nufus || 0), 0)
const say2 = (g, h) => h === 'uclu' ? HEPSI.filter(b => b.grup === g && uclu(b) && (!ulke || b.ulke === ulke)).length : topla(g, h)
const suzer = b => !suz || (suz === 'uclu' ? uclu(b) : halBul(b.k) === suz)
function ucluKur() {
  const adim = [krizde, krizde.filter(agir), krizde.filter(uclu)], son = adim[2], top = kisiler(adim[0]), uc = son.length
  $('#uclu-ozet').textContent = t('uc_ozet', { kisi: yuvarla(kisiler(son), dil), som: son.filter(b => b.ulke === 'SOM').length, haric: ozet.kuraklik.haric.map(u => M.ulke[u]).join(', ') })
  $('#uclu-adim').innerHTML = adim.map((l, i) => `<li><b>${t('uc_' + (i + 1))}</b><span>${t('uc_deger', { n: l.length, kisi: yuvarla(kisiler(l), dil) })}</span><div class="uclu-cubuk" aria-hidden="true"><i style="width:${(kisiler(l) / top * 100).toFixed(1)}%"></i></div></li>`).join('')
  $('#uclu-liste').innerHTML = son.slice().sort((a, b) => (b.k.nufus || 0) - (a.k.nufus || 0)).slice(0, 5).map(b => `<li><button type="button" data-no="${b.no}"><span><b>${kacis(b.k.ad)}</b> <small>${M.ulke[b.ulke]}</small></span><span>${t('uc_kisi', { kisi: yuvarla(b.k.nufus, dil) })}</span></button></li>`).join('')
  $('#uclu-liste').onclick = e => { const b = e.target.closest('button'); if (b) karneAc(b.dataset.no) }
  $('#uclu-goster').textContent = t('uc_goster', { uc })
  $('#uclu-goster').onclick = () => { ulkeSec(null); grup = 'k'; suz = 'uclu'; kesifYaz(); atla('kesif') }
}

/* ---------- Kıyas: N yıl geriye bakınca kaydı olan bölgelerin payı, krizde ve krizin altında ---------- */
const GERI = 15, ISARET = 10, yuzde = x => dil === 'tr' ? `%${Math.round(x)}` : `${Math.round(x)}%`
const kume = (u, g) => HEPSI.filter(b => b.grup === g && (!u || b.ulke === u))
const pay = (u, g, n, haric = []) => { const b = kume(u, g).filter(x => !haric.includes(x.ulke)), sinir = `${olcu.slice(0, 4) - n}${olcu.slice(4)}`; return 100 * b.filter(x => x.gun && x.gun >= sinir).length / b.length }
const yas = g => (new Date(olcu) - new Date(g)) / 31556952000
let egri, satirlar = []
function kiyasKur() {
  const uler = Object.keys(ozet.ulkeler), fark = u => pay(u, 'n', ISARET) - pay(u, 'k', ISARET), hic = uler.filter(u => !HEPSI.some(b => b.ulke === u && b.gun)), olan = uler.filter(u => !hic.includes(u)).sort((a, b) => fark(b) - fark(a))
  const liste = l => new Intl.ListFormat(dil === 'tr' ? 'tr' : 'en-GB', { type: 'conjunction' }).format(l.map(u => M.ulke[u])), cumle = (ad, l) => l.length ? ' ' + t(ad, { yer: liste(l) }) : ''
  const tam = x => String(Math.round(x)), pan = $('#ky-paneller')
  $('#kiyas-ozet').textContent = t('ky_ozet', { n: ISARET, a: tam(pay(null, 'k', ISARET)), b: tam(pay(null, 'n', ISARET)) }) + cumle('ky_geride', olan.filter(u => fark(u) >= 5)) + cumle('ky_ters', olan.filter(u => fark(u) <= -5)) + cumle('ky_hic', hic) + (hic.length === 1 ? ' ' + t('ky_haric', { a: tam(pay(null, 'k', ISARET, hic)), b: tam(pay(null, 'n', ISARET, hic)) }) : '')
  const adet = u => t('ky_bolge', { k: kume(u, 'k').length, a: kume(u, 'n').length })
  pan.innerHTML = `<div class="ky-egri"><h4>${M.metin.bes_ulke}</h4><p>${adet(null)}</p></div><div class="ky-ulkeler"><h4 id="ky-yil"></h4><ul>${olan.map(u => `<li><span class="ky-ad"><b>${M.ulke[u]}</b><small>${adet(u)}</small></span></li>`).join('')}${hic.map(u => `<li><span class="ky-ad"><b>${M.ulke[u]}</b><small>${adet(u)}</small></span><span class="ky-hic">${M.metin.l_yok}</span></li>`).join('')}</ul></div>`
  const basamak = g => { const b = kume(null, g), y = b.filter(x => x.gun).map(x => yas(x.gun)).filter(x => x <= GERI).sort((p, q) => p - q); return y.map((x, i) => [x, 100 * (i + 1) / b.length]) }
  const svg = yap('svg', { role: 'img', 'aria-label': t('ky_panel', { yer: M.metin.bes_ulke, n: ISARET, a: tam(pay(null, 'k', ISARET)), b: tam(pay(null, 'n', ISARET)) }) }); pan.firstChild.append(svg)
  egri = { svg, k: basamak('k'), n: basamak('n') }; egri.ust = Math.ceil(Math.max(egri.k.at(-1)[1], egri.n.at(-1)[1]) / 20) * 20
  satirlar = olan.map((u, i) => { const e = yap('svg', { role: 'img', 'aria-label': t('ky_panel', { yer: M.ulke[u], n: ISARET, a: tam(pay(u, 'k', ISARET)), b: tam(pay(u, 'n', ISARET)) }) }); pan.querySelectorAll('li')[i].append(e); return { u, svg: e } })
  const gez = e => { const r = svg.getBoundingClientRect(); kiyasIsaret(Math.max(1, Math.min(GERI, Math.round((e.clientX - r.left) / r.width * GERI)))) }
  svg.addEventListener('pointermove', gez); svg.addEventListener('pointerdown', gez); svg.addEventListener('pointerleave', e => e.pointerType === 'mouse' && kiyasIsaret(ISARET))
  let w = 0; new ResizeObserver(e => { const y = Math.round(e[0].contentRect.width); if (y && y !== w) { w = y; kiyasCiz() } }).observe(pan)
  const yillar = [3, 5, 10, 15]
  $('#ky-tablo').innerHTML = `<table><caption>${M.metin.ky_tablo}</caption><thead><tr><td></td>${yillar.map(n => `<th scope="col">${t('ky_son', { n })}</th>`).join('')}</tr></thead><tbody>${[null, ...olan, ...hic].map(u => `<tr><th scope="row">${u ? M.ulke[u] : M.metin.bes_ulke}</th>${yillar.map(n => `<td>${tam(pay(u, 'k', n))} / ${tam(pay(u, 'n', n))}</td>`).join('')}</tr>`).join('')}</tbody></table>`
}
function kiyasCiz() {
  const { svg, k, n, ust } = egri, W = svg.parentNode.clientWidth, H = 306, alt = H - 26, X = x => x / GERI * W, Y = y => alt - y / ust * (alt - 20); Object.assign(egri, { X, Y, alt })
  const yol = l => l.reduce((d, [x, y]) => d + `H${X(x).toFixed(1)}V${Y(y).toFixed(1)}`, `M0 ${alt}`) + `H${W}`
  const geri = l => { let d = `V${Y(l.at(-1)[1]).toFixed(1)}`; for (let i = l.length - 1; i >= 0; i--) d += `H${X(l[i][0]).toFixed(1)}V${Y(i ? l[i - 1][1] : 0).toFixed(1)}`; return d + 'H0Z' }
  nitelik(svg, { width: W, height: H, viewBox: `0 0 ${W} ${H}` })
  svg.innerHTML = `<rect width="${W}" height="${H}" fill="transparent"/><path class="ky-aralik" d="${yol(n)}${geri(k)}"/>${[...Array(ust / 20).keys()].map(i => (i + 1) * 20).map(y => `<path class="ky-izgara" d="M0 ${Y(y)}H${W}"/><text x="0" y="${Y(y) - 5}">${yuzde(y)}</text>`).join('')}
    <path class="ky-taban" d="M0 ${alt}H${W}"/>${[5, 10, 15].map(a => `<text x="${X(a)}" y="${H - 6}" text-anchor="${a === GERI ? 'end' : 'middle'}">${t('ky_eksen', { n: a })}</text>`).join('')}
    <path class="ky-n" d="${yol(n)}"/><path class="ky-k" d="${yol(k)}"/><g class="ky-ust"></g>`
  kiyasIsaret(ISARET)
}
function kiyasIsaret(n) {
  $('#ky-yil').textContent = t('ky_isaret', { n })
  const { svg, X, Y, alt } = egri, a = pay(null, 'k', n), b = pay(null, 'n', n), x = X(n), son = n > 12, yan = son ? 'end' : 'start', dx = son ? -10 : 10
  svg.querySelector('.ky-ust').innerHTML = `<path class="ky-imlec" d="M${x} 20V${alt}"/><circle class="ky-nokta n" cx="${x}" cy="${Y(b)}" r="5"/><circle class="ky-nokta" cx="${x}" cy="${Y(a)}" r="5.5"/>
    <text class="ky-deger n" x="${x + dx}" y="${Y(b) - 10}" text-anchor="${yan}">${yuzde(b)}</text>${Y(a) + 24 > alt ? '' : `<text class="ky-deger" x="${x + dx}" y="${Y(a) + 22}" text-anchor="${yan}">${yuzde(a)}</text>`}`
  for (const { u, svg: e } of satirlar) {   // iki nokta: küçük olanın sayısı soluna, büyük olanınki sağına
    const W = e.parentNode.clientWidth - e.previousElementSibling.offsetWidth - 12, k = pay(u, 'k', n), m = pay(u, 'n', n), Z = v => 46 + v / 100 * (W - 92), sol = k <= m, yakin = Math.round(k) === Math.round(m)
    nitelik(e, { width: W, height: 34, viewBox: `0 0 ${W} 34` })
    e.innerHTML = `<path class="ky-izgara" d="M46 17H${W - 46}"/><path class="ky-fark" d="M${Z(k)} 17H${Z(m)}"/><circle class="ky-nokta n" cx="${Z(m)}" cy="17" r="6"/><circle class="ky-nokta" cx="${Z(k)}" cy="17" r="6.5"/>
      <text class="ky-deger" x="${Z(k) + (sol ? -12 : 12)}" y="23" text-anchor="${sol ? 'end' : 'start'}">${yuzde(k)}</text>${yakin ? '' : `<text class="ky-deger n" x="${Z(m) + (sol ? 12 : -12)}" y="23" text-anchor="${sol ? 'start' : 'end'}">${yuzde(m)}</text>`}`
  }
}

/* ---------- Nüfus: ülke nüfusunun ne kadarı krizdeki bölgelerde yaşıyor (yığılmış çubuk) ---------- */
function nufusKur() {
  const s = Object.keys(ozet.ulkeler).map(u => { const l = HEPSI.filter(b => b.ulke === u), k = f => kisiler(l.filter(f)), top = kisiler(l), acil = k(b => b.k.aclik.duzey >= 4), kriz = k(b => b.k.aclik.duzey === 3); return { u, top, acil, kriz, pay: 100 * (acil + kriz) / top } }).sort((a, b) => b.pay - a.pay)
  const tam = x => String(Math.round(x)), cok = s.slice().sort((a, b) => b.acil + b.kriz - a.acil - a.kriz)[0]
  $('#kn-baslik').textContent = t('kn_baslik', { yer: M.ulke[s[0].u], a: tam(s[0].pay) })
  $('#kn-ozet').textContent = t('kn_ozet', { b: tam(s[1].pay), cok: M.ulke[cok.u], kisi: yuvarla(cok.acil + cok.kriz, dil) })
  $('#kn-liste').innerHTML = s.map(x => `<li><b>${M.ulke[x.u]}</b><span>${t('kn_satir', { a: tam(x.pay), kisi: yuvarla(x.acil + x.kriz, dil) })}</span><div class="kn-cubuk" aria-hidden="true">${[['acil', x.acil], ['kriz', x.kriz], ['alti', x.top - x.acil - x.kriz]].map(([z, n]) => n ? `<i class="z-${z}" style="flex:${(n / x.top).toFixed(4)} 1 0"></i>` : '').join('')}</div></li>`).join('')
}

/* ---------- Kuraklık: bölge değerlerinin dağılımı, krizde ve altında (kutu) ---------- */
function kurakKur() {
  const deger = (u, g) => HEPSI.filter(b => b.ulke === u && b.grup === g && b.k.kurak != null).map(b => b.k.kurak).sort((a, b) => a - b)
  const q = (v, p) => { const i = (v.length - 1) * p, a = Math.floor(i); return v[a] + (i - a) * ((v[a + 1] ?? v[a]) - v[a]) }   // R'deki varsayılan yöntem (tür 7)
  const s = Object.keys(ozet.ulkeler).filter(u => !ozet.kuraklik.haric.includes(u)).map(u => { const k = deger(u, 'k'), n = deger(u, 'n'); return { u, k, n, fark: q(k, .5) - q(n, .5) } }).sort((a, b) => a.fark - b.fark), ayri = s.filter(x => x.fark <= -.5)
  const agirPay = g => { const l = HEPSI.filter(b => b.grup === g && b.k.kurak != null); return String(Math.round(100 * l.filter(b => b.k.kurak <= ozet.kuraklik.agir).length / l.length)) }, ond = x => x.toLocaleString(dil === 'tr' ? 'tr-TR' : 'en-GB', { maximumFractionDigits: 1, minimumFractionDigits: 1 })
  $('#kq-ozet').textContent = t(ayri.length ? 'kq_ozet' : 'kq_ozet_yok', { a: agirPay('k'), b: agirPay('n'), yer: ayri.map(x => M.ulke[x.u]).join(', ') })
  $('#kq-liste').innerHTML = '<li class="kq-bas" aria-hidden="true"><span class="ky-ad"></span></li>' + s.map(x => `<li><span class="ky-ad"><b>${M.ulke[x.u]}</b><small>${t('ky_bolge', { k: x.k.length, a: x.n.length })}</small></span></li>`).join('')
  $('#kq-tablo').innerHTML = `<table><caption>${M.metin.kq_tablo}</caption><tbody>${s.map(x => `<tr><th scope="row">${M.ulke[x.u]}</th><td>${ond(q(x.k, .5))} / ${ond(q(x.n, .5))}</td></tr>`).join('')}</tbody></table>`
  const satir = $$('#kq-liste li'), ALT = -5, UST = 1
  const svgler = [null, ...s].map((x, i) => { const e = yap('svg', x ? { role: 'img', 'aria-label': t('kq_satir', { yer: M.ulke[x.u], a: ond(q(x.k, .5)), b: ond(q(x.n, .5)) }) } : {}); satir[i].append(e); return e })
  const ciz = () => svgler.forEach((e, i) => {
    const W = e.parentNode.clientWidth - e.previousElementSibling.offsetWidth - 12, H = i ? 65 : 30, X = v => (Math.max(ALT, Math.min(UST, v)) - ALT) / (UST - ALT) * W, x = s[i - 1]; if (W < 40) return
    nitelik(e, { width: W, height: H, viewBox: `0 0 ${W} ${H}` })
    const zemin = `<rect class="kq-bolge" x="0" y="0" width="${X(ozet.kuraklik.agir)}" height="${H}"/><path class="ky-izgara" d="M${X(0)} ${i ? 0 : 22}V${H}"/>`
    const kutu = (v, y, c) => `<path class="kq-uzun ${c}" d="M${X(q(v, .1))} ${y}H${X(q(v, .9))}"/><path class="kq-kutu ${c}" d="M${X(q(v, .25))} ${y}H${X(q(v, .75))}"/><circle class="ky-nokta ${c}" cx="${X(q(v, .5))}" cy="${y}" r="5.5"/>`
    e.innerHTML = zemin + (x ? kutu(x.k, 22, '') + kutu(x.n, 45, 'n') : `<text x="${X(ozet.kuraklik.agir) - 8}" y="19" text-anchor="end">${M.metin.kq_esik}</text><text x="${X(0)}" y="17" text-anchor="middle">${M.metin.kq_eksen}</text>`)
  })
  let w = 0; new ResizeObserver(e => { const y = Math.round(e[0].contentRect.width); if (y && y !== w) { w = y; ciz() } }).observe($('#kq-liste'))
}

/* Sekmeler: ok tuşlarıyla gezilir, yalnız seçili olan Tab sırasındadır */
function sekmeKur() {
  const s = [...$$('#sekmeler [role=tab]')], sec = b => { for (const x of s) { const a = x === b; x.setAttribute('aria-selected', a); x.tabIndex = a ? 0 : -1; document.getElementById(x.getAttribute('aria-controls')).hidden = !a } }
  $('#sekmeler').onclick = e => { const b = e.target.closest('button'); if (b) sec(b) }
  $('#sekmeler').onkeydown = e => { const i = s.indexOf(document.activeElement), y = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: s.length - 1 }[e.key]; if (y == null) return; e.preventDefault(); const b = s[(y + s.length) % s.length]; sec(b); b.focus() }
}

/* ---------- Harita: yalnız beş ülke. Zemin açlık düzeyi, nokta su kaydı. ---------- */
const kap = $('#harita'); let H = null
// Nijerya geniş ekranda sola yaklaştırılır, telefonda alta alınır. [boylam, enlem] kayması
const kayma = u => u !== 'NGA' ? [0, 0] : dar.matches ? [30.6, -21.6] : [13.4, -1.5]
const ETIKET = { KEN: [41.9, -3.2, 'start'], ETH: [34.6, 13.6, 'end'], SOM: [51.4, 2.4, 'end'], UGA: [29.6, -2.4, 'start'], NGA: [2.8, 14.3, 'start'] }
const kutuBul = u => {
  const [a, b, c, d] = ozet.ulkeler[u].kutu, [x, y] = kayma(u); return [a + x, -(d + y), c + x, -(b + y)]
}
const birlestir = l => l.reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])])
async function haritaKur() {
  const veri = await al('bolgeler').catch(h => { kap.innerHTML = `<p class="hata">${M.metin.acilamadi}</p>`; throw h })
  const svg = yap('svg', { role: 'img', 'aria-label': M.metin.harita_ozet }), zemin = {}, nokta = yap('g', { class: 'dolu' }), ust = yap('g', { class: 'vurgu' }, '<path class="uzeri"/><path class="secili-dis"/><path class="secili"/>'), ad = yap('g', { class: 'adlar' })
  const yer = {}
  for (const u in ozet.ulkeler) { zemin[u] = yap('g', { class: 'z' }); svg.append(zemin[u]); ad.append(yap('text', { 'data-u': u }, M.ulke[u])) }
  ad.append(yap('text', { 'data-u': 'not', class: 'not' }, M.metin.nijerya_not)); svg.append(nokta, ust, ad)
  for (const f of veri.features) {
    const { no, u, d } = f.properties, pol = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates
    const yol = pol.map(p => p.map(r => 'M' + r.map(([x, y]) => `${x} ${+(-y).toFixed(4)}`).join('L') + 'Z').join('')).join('')
    zemin[u].append(yap('path', { d: yol, 'data-no': no, class: 'd' + d }))
    let en = [0]; for (const p of pol) { let A = 0, X = 0, Y = 0; const r = p[0]; for (let i = 0; i < r.length - 1; i++) { const c = r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1]; A += c; X += (r[i][0] + r[i + 1][0]) * c; Y += (r[i][1] + r[i + 1][1]) * c } if (Math.abs(A / 2) > en[0]) en = [Math.abs(A / 2), X / 3 / A, Y / 3 / A] }
    const xs = pol.flat(2).map(a => a[0]), ys = pol.flat(2).map(a => a[1])
    yer[no] = { alan: en[0], x: en[1], y: -en[2], yol, u, kutu: [Math.min(...xs), -Math.max(...ys), Math.max(...xs), -Math.min(...ys)] }
  }
  kap.replaceChildren(svg); H = { svg, zemin, nokta, ust: [...ust.children], ad: [...ad.children], yer, vb: null }
  yerlestir(); haritaBoya(); bak(false); if (secili) { vurgula(secili, 1); bolgeyeGit(secili, false) }
  svg.addEventListener('click', e => { if (surukledi) return; const no = e.target.dataset.no; if (no) karneAc(no); else karneKapat() })
  svg.addEventListener('pointermove', e => { ipucu(e); if (e.pointerType === 'mouse') { const no = e.target.dataset?.no; H.ust[0].setAttribute('d', no ? yer[no].yol : ''); no && H.ust[0].setAttribute('transform', tasi(yer[no].u)) } })
  svg.addEventListener('pointerleave', () => { $('#ipucu').hidden = true; H.ust[0].setAttribute('d', '') })
  let en = kap.clientWidth; new ResizeObserver(() => { if (kap.clientWidth !== en) { en = kap.clientWidth; yerlestir(); if (secili) bolgeyeGit(secili, false); else bak(false) } }).observe(kap)
}
const tasi = u => { const [x, y] = kayma(u); return `translate(${x} ${-y})` }
function yerlestir() {
  for (const u in H.zemin) H.zemin[u].setAttribute('transform', tasi(u))
}
function haritaBoya() {
  if (!H) return
  H.nokta.replaceChildren(...HEPSI.filter(b => b.grup === grup && (!ulke || b.ulke === ulke) && suzer(b)).map(b => yap('use', { href: '#i-' + halBul(b.k), 'data-no': b.no })))
  for (const u in H.zemin) H.zemin[u].classList.toggle('geri', !!ulke && ulke !== u)
  olcekle()
}
/* Nokta boyu bölgeye göre: küçük bölgede küçük, büyükte en çok 6 piksel. Yakınlaşınca ekrandaki boyu aynı kalır. */
function olcekle() {
  if (!kap.clientWidth) return
  const [, , w, h] = H.vb || [0, 0, 1, 1], pd = Math.min(kap.clientWidth / w, kap.clientHeight / h); H.pd = pd
  for (const e of H.nokta.children) { const y = H.yer[e.dataset.no], [kx, ky] = kayma(y.u), r = Math.max(2, Math.min(5.6, .4 * Math.sqrt(y.alan) * pd)); e.setAttribute('transform', `translate(${y.x + kx} ${y.y - ky}) scale(${r / 5 / pd})`) }
  for (const e of H.ad) {
    const n = e.dataset.u, u = n === 'not' ? 'NGA' : n, [x, y, yan] = n === 'not' ? [2.8, 3.9, 'start'] : ETIKET[u], [kx, ky] = kayma(u)
    nitelik(e, { transform: `translate(${x + kx} ${-(y + ky)}) scale(${1 / pd})`, 'text-anchor': yan, y: n === 'not' ? 12 : 0 }); e.style.display = ulke ? 'none' : ''
  }
}
let kare = 0
function gorunum(vb, canli = true) {
  cancelAnimationFrame(kare); const eski = H.vb; H.vb = vb; const yaz = v => H.svg.setAttribute('viewBox', v.map(x => x.toFixed(4)).join(' '))
  olcekle(); if (!canli || sakin || !eski) return yaz(vb)
  const bas = performance.now(), adim = z => { const k = Math.min(1, (z - bas) / 550), e = 1 - (1 - k) ** 4; yaz(vb.map((x, i) => eski[i] + (x - eski[i]) * e)); if (k < 1) kare = requestAnimationFrame(adim) }
  kare = requestAnimationFrame(adim)
}
function sigdir(k, pay) {   // kutuyu, kabın oranına tamamlanmış görünüme çevirir
  const o = kap.clientWidth / kap.clientHeight; let w = (k[2] - k[0]) * pay, h = (k[3] - k[1]) * pay; if (w / h < o) w = h * o; else h = w / o
  return [(k[0] + k[2]) / 2 - w / 2, (k[1] + k[3]) / 2 - h / 2, w, h]
}
function bak(canli = true) {
  if (!H || !kap.clientWidth) return
  H.svg.classList.remove('yakin')
  if (ulke) return gorunum(sigdir(kutuBul(ulke), 1.08), canli)
  const k = birlestir(Object.keys(ozet.ulkeler).map(kutuBul)); k[1] -= dar.matches ? .3 : .2; k[3] += dar.matches ? 1.6 : .6; gorunum(sigdir(k, 1.05), canli)
}
function yaklas(c, m) { const [x, y, w, h] = H.vb, [a, b] = m || [x + w / 2, y + h / 2], W = Math.min(60, Math.max(.8, w * c)), O = W / w; H.svg.classList.add('yakin'); gorunum([a - (a - x) * O, b - (b - y) * O, W, h * O]) }
function bolgeyeGit(no, canli = true) {
  if (!H) return
  const y = H.yer[no], [kx, ky] = kayma(y.u), k = [y.kutu[0] + kx, y.kutu[1] - ky, y.kutu[2] + kx, y.kutu[3] - ky], en = Math.max(k[2] - k[0], k[3] - k[1]), g = sigdir(k, Math.max(3, .5 / en)); H.svg.classList.add('yakin'); gorunum(g, canli)
}
function vurgula(no, ac) { if (!H) return; for (const e of H.ust.slice(1)) { e.setAttribute('d', ac && no ? H.yer[no].yol : ''); if (ac && no) e.setAttribute('transform', tasi(H.yer[no].u)) } }
/* Sürükleme: farede hep, dokunmada yalnız yakınlaşınca (yoksa sayfa kayar) */
let surukledi = false
{
  let b = null
  kap.addEventListener('pointerdown', e => { if (!H || e.button) return; surukledi = false; if (e.pointerType !== 'mouse' && !H.svg.classList.contains('yakin')) return; b = [e.clientX, e.clientY, ...H.vb] })
  addEventListener('pointermove', e => { if (!b) return; const dx = e.clientX - b[0], dy = e.clientY - b[1]; if (!surukledi && Math.hypot(dx, dy) < 5) return; surukledi = true; kap.classList.add('tutuyor'); $('#ipucu').hidden = true; H.vb = [b[2] - dx / H.pd, b[3] - dy / H.pd, b[4], b[5]]; cancelAnimationFrame(kare); H.svg.setAttribute('viewBox', H.vb.join(' ')) })
  for (const o of ['pointerup', 'pointercancel']) addEventListener(o, () => { b = null; kap.classList.remove('tutuyor') })
}
$('#yakin-dugme').innerHTML = ['yakinlas', 'uzaklas', 'tumune_don'].map(a => `<button type="button">${M.metin[a]}</button>`).join('')
$$('#yakin-dugme button').forEach((b, i) => b.onclick = () => H && [() => yaklas(.6), () => yaklas(1.65), () => bak()][i]())
$('#zemin').innerHTML = `<span>${M.metin.zemin}</span> ${['alti', 'kriz', 'acil'].map(z => `<span><i class="z-${z}"></i>${M.metin['z_' + z]}</span>`).join('')}`

/* ---------- Süzgeç ve liste: haritanın yazılı karşılığı ---------- */
const ILK = 40; let kadar = ILK
$('.ulkeler').innerHTML = `<button type="button" data-ulke="">${M.metin.hepsi}</button>` + Object.keys(ozet.ulkeler).map(k => `<button type="button" data-ulke="${k}">${M.ulke[k]}</button>`).join('')
$('.yillar').insertAdjacentHTML('beforeend', `<span class="secim">${Object.keys(ozet.sinirlar).map(y => `<button type="button" data-yil="${y}" aria-label="${t('yil_dugme', { n: +y })}">${y}</button>`).join('')}</span>`)
$('.ulkeler').onclick = e => { const b = e.target.closest('button'); if (b) ulkeSec(b.dataset.ulke || null) }
$('.yillar').onclick = e => { const b = e.target.closest('button'); if (!b) return; yil = +b.dataset.yil; hepsiniYaz(); takvimDiz(); if (secili) karneYaz() }
function ulkeSec(u) { const yeni = u !== ulke; ulke = u; kadar = ILK; $('#ara').value = ''; kesifYaz(); adresYaz(yeni); bak() }
$('#gruplar').onclick = e => { const b = e.target.closest('button'); if (!b) return; grup = b.dataset.grup; suz = null; kadar = ILK; kesifYaz(b.dataset.grup) }
$('#haller').onclick = e => { const b = e.target.closest('button'); if (!b) return; const h = b.dataset.hal; suz = suz === h ? null : h; kadar = ILK; kesifYaz(); $(`#haller [data-hal=${h}]`)?.focus() }
$('#ara').oninput = () => { kadar = ILK; listeYaz() }

function kesifYaz(odakGrup) {
  if (suz && !say2(grup, suz)) suz = null
  $$('button[data-ulke]').forEach(b => b.setAttribute('aria-pressed', b.dataset.ulke === (ulke || '')))
  const bolge = topla('k') + topla('n'), taze = topla('k', 'taze'), hic = ulke && !ozet.kaynak_en_yeni[ulke].wpdx
  $('#kesif-ozet').textContent = `${t('a_kriz', { nerede: ulke ? M.ulke[ulke] : M.metin.bes_ulke, bolge, kriz: topla('k') })} ${hic ? t('a_w_hic') : t(taze ? 'a_taze_var' : 'a_taze_yok', { n: taze })}`
  const kisi = (ulke ? ozet.nufus?.ulkeler[ulke] : ozet.nufus?.hepsi)?.kriz; $('#kesif-nufus').textContent = kisi >= 100 ? t('a_nufus', { n: yuvarla(kisi, dil) }) : ''
  $('#gruplar').innerHTML = [['k', 'satir_kriz'], ['n', 'satir_alti']].map(([g, m]) => `<button type="button" data-grup="${g}" aria-pressed="${g === grup}">${M.metin[m].replace(/<small>.*/, '')} <b>${sayi(topla(g))}</b></button>`).join('')
  $('#haller').innerHTML = [...gorunenHal(grup), ...(grup === 'k' ? ['uclu'] : [])].map(h => `<button type="button" data-hal="${h}" aria-pressed="${h === suz}"${say2(grup, h) ? '' : ' disabled'}>${h === 'uclu' ? M.metin.uc_suz : isaret(h) + t('l_' + h)} <b>${sayi(say2(grup, h))}</b></button>`).join('')
  if (odakGrup) $(`[data-grup=${odakGrup}]`).focus()
  haritaBoya(); listeYaz()
}
function listeYaz() {
  const q = sade($('#ara').value.trim()), l = $('#liste')
  if (!ulke && !q && !suz) {   // ilk bakış: beş ülke yan yana
    $('#liste-say').textContent = t('liste_say', { n: topla(grup) })
    const enCok = Math.max(...Object.keys(ozet.ulkeler).map(u => topla(grup, null, u)))
    l.innerHTML = `<ul class="ulke-liste">${Object.keys(ozet.ulkeler).map(u => {
      const n = topla(grup, null, u), son = HEPSI.filter(b => b.ulke === u && b.grup === grup).map(b => b.gun).sort().at(-1)
      return `<li><button type="button" data-ulke="${u}"><span class="u">${M.ulke[u]}</span><span class="b">${t(grup === 'k' ? 'ulke_kriz' : 'ulke_alti', { bolge: sayim[u].bolge, kriz: n })}</span>
        <span class="cubuk" style="width:${(n / enCok * 100).toFixed(1)}%">${gorunenHal(grup, u).map(h => topla(grup, h, u) ? `<i class="c-${h}" style="flex:${topla(grup, h, u)}"></i>` : '').join('')}</span>
        <span class="s">${son ? t('ulke_son', { ay: ay(son) }) : M.metin.l_yok}</span></button></li>` }).join('')}</ul>`
    l.querySelectorAll('button').forEach(b => b.onclick = () => { ulkeSec(b.dataset.ulke); $(`.ulkeler [data-ulke=${ulke}]`).focus({ preventScroll: true }) })
    return
  }
  const sonuc = HEPSI.filter(b => (b.grup === grup || q && !suz) && (!ulke || b.ulke === ulke) && suzer(b) && (!q || b.ara.includes(q))).sort((a, b) => b.k.aclik.duzey - a.k.aclik.duzey || a.k.ad.localeCompare(b.k.ad, dil))
  $('#liste-say').textContent = t('liste_say', { n: sonuc.length })
  l.innerHTML = !sonuc.length ? `<p class="bos">${M.metin.liste_bos}</p>` : `<ul class="bolge-liste">${sonuc.slice(0, kadar).map(({ no, k, gun: g }) => `<li><button type="button" data-no="${no}">${isaret(halBul(k))}<span class="a">${kacis(k.ad)}<small>${kacis([k.ust, !ulke && M.ulke[k.ulke]].filter(Boolean).join(', '))}</small></span><span class="t">${g ? ay(g) : k.su.wpdx.kayit ? M.metin.t_tarihsiz : M.metin.l_yok}<small>${t('duzey_kisa', { n: k.aclik.duzey })}</small></span></button></li>`).join('')}</ul>` +
    (sonuc.length > kadar ? `<button type="button" class="daha">${t('daha', { n: Math.min(ILK, sonuc.length - kadar) })}</button>` : '')
  l.querySelectorAll('[data-no]').forEach(b => b.onclick = () => { karneAc(b.dataset.no); bolgeyeGit(b.dataset.no) })
  const d = l.querySelector('.daha'); if (d) d.onclick = () => { const ilk = kadar; kadar += ILK; listeYaz(); $$('.bolge-liste button')[ilk]?.focus() }
}

/* ---------- Ortak yazılar ---------- */
function hepsiniYaz() {
  sayim = say(karneler, sinirlar())
  $$('button[data-yil]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.yil === yil))
  takvimYaz(); kesifYaz(); notlariYaz(); adresYaz()
}
const esikSay = e => krizde.filter(b => b.k.kurak != null && b.k.kurak <= e && !b.k.su.wpdx.kayit).length
function notlariYaz() {
  const enYuksek = Math.max(...HEPSI.map(b => b.k.aclik.duzey)), d = { ...ozet.nufus, ...yilDeger(), gun: gun(olcu), varsayilan: ozet.varsayilan, fark: ozet.cok_eski_farki, e14: esikSay(-1.4), e16: esikSay(-1.6), kitlik: enYuksek < 5 ? M.metin.kitlik_yok : '',
    yardim_yer: Object.entries(sayim).filter(([, u]) => u.yardim).map(([k, u]) => t('yardim_say', { ad: M.ulke[k], n: u.yardim })).join(', ') }
  $('#notlar').innerHTML = M.notlar.filter(x => (ozet.nufus || !x.includes('{nufus_yil}')) && [...x.matchAll(/\{(\w+)\}/g)].every(y => y[1] in d)).map(x => `<li>${x.replace(/\{(\w+)\}/g, (y, a) => a in d ? (typeof d[a] === 'number' ? sayi(d[a]) : d[a]) : y)}</li>`).join('')
}
const enYeni = k => Object.values(ozet.kaynak_en_yeni).map(x => x[k]).filter(Boolean).sort().at(-1)
$('#kaynak-liste').innerHTML = `<dt>${M.metin.k_aclik}: <a href="https://fews.net/">FEWS NET</a></dt><dd>${t('k_aclik_ne', { ay: ay(HEPSI[0].k.aclik.baslangic) })}</dd>` +
  (ozet.nufus ? `<dt>${M.metin.k_nufus}: <a href="https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE">GHS-POP</a></dt><dd>${t('k_nufus_ne')}</dd>` : '') +
  `<dt>${M.metin.kurak_baslik}: SPEI-12</dt><dd>${t('k_kurak_ne')}</dd>` +
  Object.entries(M.su).map(([k, v]) => `<dt>${M.metin.k_su}: <a href="${v.url}">${v.ad}</a></dt><dd>${v.ne} ${t('k_en_yeni', { gun: gun(enYeni(k)) })}</dd>`).join('') +
  (M.metin.k_baska ? `<dt>${M.metin.k_baska}</dt><dd>${M.metin.k_baska_ne}</dd>` : '') + `<dt>${M.metin.k_soru}</dt><dd>${M.metin.k_soru_ne}</dd><dd class="onay">${M.metin.k_onay}</dd>`

/* Adres: #<bölge kodu>&yil=5&ulke=KEN. Eski bağlantılar da çalışır, öteki dilin bağlantısı aynı yeri açar. */
const oteki = $('#dil').getAttribute('href')
/* ekle: ülke seçimi ve karne açma geçmişe yazılır, geri tuşu onları geri alır. Ötekiler (yıl) bulunulan adımı günceller. */
function adresYaz(ekle, durum = null) {
  const a = [secili || '', yil !== ozet.varsayilan && `yil=${yil}`, ulke && `ulke=${ulke}`].filter((x, i) => x || !i).join('&'), yer = a ? '#' + a : location.pathname + location.search
  if (ekle) { history.scrollRestoration = 'manual'; history.pushState(durum, '', yer); history.scrollRestoration = 'auto' } else history.replaceState(history.state, '', yer)   // manual: geri gelince sayfa zıplamaz
  $('#dil').href = oteki + (a ? '#' + a : '')
}
function adresOku() {
  const [no, ...d] = decodeURIComponent(location.hash.slice(1)).split('&'), p = new URLSearchParams((no.includes('=') ? [no, ...d] : d).join('&'))
  yil = ozet.sinirlar[p.get('yil')] ? +p.get('yil') : ozet.varsayilan; ulke = ozet.ulkeler[p.get('ulke')] ? p.get('ulke') : null
  return karneler[no] ? no : null
}

/* ---------- Karne ---------- */
// Nüfus: yuvarlama ve cümleler ortak (hesap.js, metin.toml). Veri gelmemişse satır hiç çıkmaz. Yaşayan ile aç olan karıştırılmaz.
const nufusYaz = k => { const n = k.nufus; return !ozet.nufus ? '' : `<p class="nufus"><b>${n == null ? t('n_yok') : n === 0 ? t('n_sifir') : n < 100 ? t('n_az') : t('n_kisi', { n: yuvarla(n, dil) })}</b> ${n ? t('n_degil') : ''} ${k.nufus_guvensiz ? t('n_guvensiz') : ''} <span class="k">${n == null ? '' : t('n_kaynak')}</span></p>` }
function karneAc(no, odak = true, gecmis = true) {
  const ilkKez = $('#karne').hidden; if (ilkKez) donus = document.activeElement
  secili = no; vurgula(no, 1); $('#ipucu').hidden = true; $$('.dolu .secili').forEach(e => e.classList.remove('secili')); noktalar.get(no)?.classList.add('secili')
  karneYaz(); const a = $('#karne'); a.hidden = false; a.scrollTop = 0; document.body.classList.add('karneli'); if (odak) a.focus({ preventScroll: true }); adresYaz(gecmis && ilkKez, { karne: 1 })
}
const kurakYaz = k => {
  const d = k.kurak; if (d == null) return `<p>${M.metin[ozet.kuraklik.haric.includes(k.ulke) ? 'kurak_haric' : 'kurak_yok']}</p>`
  const ad = d <= -2 ? 'asiri' : d <= ozet.kuraklik.agir ? 'agir' : d <= ozet.kuraklik.orta ? 'orta' : 'olagan'
  return `<p>${t('kurak_' + ad)}</p><p class="k">${t('kurak_deger', { d: d.toLocaleString(dil === 'tr' ? 'tr-TR' : 'en-GB', { maximumFractionDigits: 2, minimumFractionDigits: 2 }) })}</p>`
}
function karneYaz() {
  const k = karneler[secili], kriz = k.aclik.duzey >= KRIZ, h = halBul(k), S = M.su, w = k.su.wpdx
  const bas = M.metin[kriz ? (h === 'taze' ? 'h_kriz_taze' : 'h_kor') : (h === 'taze' ? 'h_alti_taze' : 'h_alti')]
  const satir = ([ad, s]) => `<tr><th scope="row">${S[ad]?.ad || ad}</th><td>${s.kayit ? sayi(s.kayit) : M.metin.t_yok}</td><td>${s.kayit ? (s.en_yeni ? gun(s.en_yeni) : M.metin.t_tarihsiz) : ''}</td></tr>`
  $('#karne').setAttribute('aria-labelledby', 'karne-ad')
  $('#karne').innerHTML = `<button type="button" class="kapat" aria-label="${M.metin.karne_kapat}">×</button>
    <h2 id="karne-ad">${kacis(k.ad)}</h2><p class="yer">${kacis([k.ust, M.ulke[k.ulke]].filter(Boolean).join(', '))}</p>${k.kusak ? `<p class="kusak">${t('karne_kusak', { ad: kacis(k.kusak) })}</p>` : ''}
    <div class="hukum">${isaret(h)}<p><b>${bas}</b><br>${t('b_wpdx', { hal: t('hal_' + h) })}</p></div>
    ${nufusYaz(k)}
    <h3>${M.metin.duzey_baslik}</h3>
    <ol class="duzey">${[1, 2, 3, 4, 5].map(d => `<li class="d${d}"${d === k.aclik.duzey ? ' aria-current="true"' : ''}><b>${d}</b>${M.metin['duzey_' + d]}</li>`).join('')}</ol>
    <p class="k">${t('duzey_kaynak', { ay: ay(k.aclik.baslangic) })}</p>
    ${k.aclik.yardim_dahil ? `<p class="not">${M.metin.yardim}</p>` : ''}
    <h3>${M.metin.kurak_baslik}</h3>
    ${kurakYaz(k)}
    <h3>${M.metin.su_baslik}</h3>
    <table><thead><tr><th scope="col">${M.metin.t_kaynak}</th><th scope="col">${M.metin.t_kayit}</th><th scope="col">${M.metin.t_en_yeni}</th></tr></thead><tbody>${Object.entries(k.su).map(satir).join('')}</tbody></table>
    <p class="k">${w.kurum ? t('kurum_wpdx', { n: w.kurum }) : M.metin.kurum_yok}</p>
    <p class="not">${M.metin.karne_uyari}</p>
    <button type="button" class="goster">${M.metin.haritada_gor}</button>`
  $('#karne .kapat').onclick = karneKapat
  $('#karne .goster').onclick = () => { const no = secili; if (dar.matches) karneKapat(); $('#harita-kap').scrollIntoView({ behavior: sakin ? 'instant' : 'smooth', block: 'center' }); if (H) { vurgula(no, 1); bolgeyeGit(no) } else { ilkBolge = no } }
}
let ilkBolge = null, kapaniyor = false
function karneGizle() {
  vurgula(null, 0); $$('.dolu .secili').forEach(e => e.classList.remove('secili')); secili = null; $('#karne').hidden = true; document.body.classList.remove('karneli')
  const d = donus?.isConnected ? donus : donus?.dataset?.no && $(`#liste [data-no="${donus.dataset.no}"]`); if (d && d !== document.body) d.focus({ preventScroll: true }); donus = null
}
function karneKapat() {
  if ($('#karne').hidden) return
  karneGizle(); if (history.state?.karne) { kapaniyor = true; history.back() } else adresYaz()   // karne için eklenen adım geri alınır, geçmişte boş adım kalmaz
}
addEventListener('keydown', e => { if (e.key !== 'Escape') return; if ($('#menu').open) { $('#menu').open = false; $('#menu summary').focus() } else karneKapat() })

/* Bölümlere atlama: adres bölge ve ülkeyi taşıdığı için # ile değil, kaydırarak. Odak da oraya gider, klavyeyle oradan sürer. */
function atla(id) {
  const e = document.getElementById(id), b = e.matches('h1') ? e : e.querySelector('h2')
  if (id === 'manset') scrollTo({ top: 0 }); else e.scrollIntoView()
  b.tabIndex = -1; b.focus({ preventScroll: true })
}
for (const a of $$('#menu a, .basa')) a.onclick = e => { e.preventDefault(); $('#menu').open = false; atla(a.hash.slice(1)) }
addEventListener('click', e => { if (!$('#menu').contains(e.target)) $('#menu').open = false })
/* Site adı: aynı dilin açılışı, bütün seçimler sıfır. Yeni sekmede açma çalışmaya devam eder. */
$('#ana').onclick = e => {
  if (e.ctrlKey || e.metaKey || e.shiftKey) return
  e.preventDefault(); const degisti = !!(location.hash || suz || grup !== 'k')
  donus = null; karneGizle(); ulke = suz = null; grup = 'k'; yil = ozet.varsayilan; kadar = ILK; $('#ara').value = ''
  if (degisti) adresYaz(true); hepsiniYaz(); takvimDiz(); bak(false); scrollTo({ top: 0 })
}

/* Fareyle üzerine gelince ad ve tarih */
function ipucu(e) {
  const ip = $('#ipucu'), no = e.target.dataset?.no; if (e.pointerType !== 'mouse') return; ip.hidden = !no || surukledi && e.buttons; if (!no) return
  const k = karneler[no], s = k.su.wpdx
  ip.innerHTML = `<b>${kacis(k.ad)}</b>, ${M.ulke[k.ulke]}<br>${s.en_yeni ? t('ulke_son', { ay: ay(s.en_yeni) }) : t('l_' + halBul(k))}<br>${t('duzey_kisa', { n: k.aclik.duzey })}: ${M.metin['duzey_' + k.aclik.duzey]}`
  const saga = e.clientX > innerWidth - 260; ip.style.cssText = `top:${Math.min(e.clientY + 15, innerHeight - 90)}px;` + (saga ? `right:${innerWidth - e.clientX + 14}px` : `left:${e.clientX + 14}px`)
}
grafik.addEventListener('pointermove', ipucu); grafik.addEventListener('pointerleave', () => { $('#ipucu').hidden = true })
grafik.addEventListener('click', e => { const no = e.target.dataset?.no; if (no) karneAc(no) })

/* ---------- Başla ---------- */
const capa = document.getElementById(location.hash.slice(1)), ilk = adresOku(); sayim = say(karneler, sinirlar()); secili = ilk
takvimKur(); ucluKur(); kiyasKur(); nufusKur(); kurakKur(); sekmeKur(); hepsiniYaz(); takvimDiz()
if (ilk) karneAc(ilk, false, false); else if (capa?.closest('main')) capa.scrollIntoView()
// 1,8 MB'lık sınır dosyası, harita ekrana yaklaşınca iner
const basla = () => haritaKur().then(() => { if (ilkBolge) { vurgula(ilkBolge, 1); bolgeyeGit(ilkBolge) } document.documentElement.dataset.hazir = '1' })
if (ilk || ulke) basla(); else new IntersectionObserver((g, o) => { if (g[0].isIntersecting) { o.disconnect(); basla() } }, { rootMargin: '900px' }).observe($('#kesif'))
dar.addEventListener('change', () => { takvimDiz(); if (H) { yerlestir(); bak(false) } })
addEventListener('popstate', () => {
  history.scrollRestoration = 'auto'
  if (kapaniyor) { kapaniyor = false; return adresYaz() }   // karne açıkken değişen yıl ve ülke korunur
  const eski = ulke, no = secili = adresOku(); if (ulke !== eski) { kadar = ILK; $('#ara').value = '' }
  hepsiniYaz(); takvimDiz(); if (no) { karneAc(no, true, false); bolgeyeGit(no) } else { if (!$('#karne').hidden) karneGizle(); bak() }
})
