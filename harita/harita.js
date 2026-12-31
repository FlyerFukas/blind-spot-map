import * as maplibregl from './kutuphane/maplibre-gl.mjs'
import { KRIZ, hal, bak, yalnizToplu, say } from './hesap.js'

/* Metin sayfanın içinde gömülü gelir (kaynağı harita/metin.toml), sayı veri dosyalarından. İki dil ve iki sürüm bu dosyayı ortak kullanır. */
const $ = s => document.querySelector(s), $$ = s => document.querySelectorAll(s)
const M = JSON.parse($('#metin').textContent), dil = document.documentElement.lang
const renk = ad => getComputedStyle(document.documentElement).getPropertyValue('--' + ad).trim()
const telefon = matchMedia('(max-width:899px)').matches
const sakin = matchMedia('(prefers-reduced-motion:reduce)').matches
const gun = t => { const [y, a, g] = t.split('-'); return `${+g} ${M.aylar[a - 1]} ${y}` }
const ay = t => gun(t).replace(/^\d+ /, '')
const sayi = n => n.toLocaleString(dil === 'tr' ? 'tr-TR' : 'en-GB')
const kacis = s => String(s).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`)

const HAL = ['taze', 'eski', 'cok_eski', 'yok', 'tarihsiz']
const SUTUN = { taze: 0, eski: 1, cok_eski: 2, yok: 3, tarihsiz: 3 }   // tarihi bilinmeyen kaydın yaşı da bilinmiyor: "bilinmiyor" sütununda

const al = ad => fetch(new URL(`veri/${ad}.json`, import.meta.url)).then(r => { if (!r.ok) throw Error(ad); return r.json() })
const [ozet, karneler] = await Promise.all([al('ozet'), al('karneler')]).catch(hataGoster)
const kaynakSayisi = Object.keys(M.su).length, tekSurum = kaynakSayisi === 1   // tekSurum: yalnız WPdx giren yayın
let mod = tekSurum ? 'w' : 'h', yil = ozet.varsayilan, ulke = null, secili = null, kutu = null, sayim

function hataGoster(h) { $('#yukleniyor').textContent = M.metin.acilamadi; throw h }

/* Metin: {süslü} yerleri doldurur. Seçilen yıl her metinde hazırdır. */
const yilDeger = () => ({ yil, yil2: yil + ozet.cok_eski_farki, yil_ad: dil === 'tr' ? 'yıl' : yil === 1 ? 'year' : 'years', son_yil: dil === 'tr' ? `son ${yil} yıl` : yil === 1 ? 'last year' : `last ${yil} years` })
function t(ad, d = {}) {
  const hepsi = { ...yilDeger(), ...d }
  return ((d.n === 1 && M.metin[ad + '_1']) || M.metin[ad]).replace(/\{(\w+)\}/g, (x, a) => a in hepsi ? (typeof hepsi[a] === 'number' ? sayi(hepsi[a]) : hepsi[a]) : x)
}

/* Sayılar: hepsi karneler.json'daki tarihlerden, seçilen yıla göre burada bulunur. */
const sinirlar = () => ozet.sinirlar[yil]
const halBul = (k, m = mod) => hal(bak(k, m), sinirlar())
const topla = (f, uler = ulke ? [sayim[ulke]] : Object.values(sayim)) => uler.reduce((a, u) => a + (f(u) || 0), 0)
const hepsiTopla = f => topla(f, Object.values(sayim))
const hucre = (satir, sutun, m = mod) => topla(u => HAL.filter(h => SUTUN[h] === sutun).reduce((a, h) => a + (u[m][satir][h] || 0), 0))

// Uganda ve Nijerya'da WPdx dışında kaynak eklenmedi. Orada "dört kaynağa bakıldı" denmez.
const tekKaynak = u => u && Object.keys(ozet.kaynak_en_yeni[u]).length === 1 && !!ozet.kaynak_en_yeni[u].wpdx

function aciklama() {
  const taze = hucre('k', 0), c = [t('a_kriz', { nerede: ulke ? M.ulke[ulke] : M.metin.bes_ulke, bolge: topla(u => u.bolge), kriz: topla(u => u.kriz) })]
  if (mod === 'w') return [...c, tekSurum && ulke && !ozet.kaynak_en_yeni[ulke].wpdx ? t('a_w_hic') : taze ? t('a_w_var', { n: taze }) : t('a_w_yok')]
  if (tekKaynak(ulke)) return [...c, taze ? t('a_tek_var', { n: taze }) : t('a_tek_yok')]
  const bolum = Object.entries(sayim).filter(([, u]) => u.h.k.taze).map(([k, u]) => `${M.ulke[k]} ${sayi(u.h.k.taze)}`).join(', '), toplu = topla(u => u.toplu)   // toplu: taze kaydının hepsi toplu görünen bölge
  return [...c, taze ? t('a_h_var', { n: taze, bolum: ulke ? '' : ` (${bolum})` }) : t('a_h_yok'), toplu && t('a_toplu', { n: toplu, kalan: taze - toplu })]
}

function sayilariYaz() {
  sayim = say(karneler, sinirlar())
  $$('[data-m]').forEach(e => { if (/\{(yil|son_yil)/.test(M.metin[e.dataset.m])) e.innerHTML = t(e.dataset.m) })
  $('.telefon-not').hidden = !!ulke
  $('#taze-w').textContent = sayi(hucre('k', 0, 'w'))
  if (tekSurum) $('#kriz-say').textContent = sayi(topla(u => u.kriz)); else $('#taze-h').textContent = sayi(hucre('k', 0, 'h'))
  $('#gecis-aciklama').textContent = aciklama().filter(Boolean).join(' ')
  $('#kor-say').textContent = t('kor_say', { n: topla(u => u.kriz) - hucre('k', 0) })
  $$('#tablo button').forEach(b => {
    const [r, s] = b.dataset.h; b.firstChild.textContent = sayi(hucre(r, +s)); b.setAttribute('aria-pressed', kutu === b.dataset.h)
  })
  for (const [ad, deger] of [['mod', mod], ['ulke', ulke || ''], ['yil', String(yil)]]) $$(`button[data-${ad}]`).forEach(b => b.setAttribute('aria-pressed', b.dataset[ad] === deger))
  notlariYaz(); adresYaz()
}

function notlariYaz() {
  const tarihsizler = Object.entries(sayim).filter(([, u]) => u[tekSurum ? 'w' : 'h'].k.tarihsiz), taze = hepsiTopla(u => u.h.k.taze), enYuksek = Math.max(...Object.values(karneler).map(k => k.aclik.duzey))
  const d = {
    ...yilDeger(), gun: gun(ozet.olcu_gunu), varsayilan: ozet.varsayilan, fark: ozet.cok_eski_farki, en_az: ozet.toplu_en_az, taze, taze_toplu_haric: taze - hepsiTopla(u => u.toplu),
    otesi_kuyu: hepsiTopla(u => u.otesi_kuyu), otesi_bolge: hepsiTopla(u => u.otesi_bolge), tarihsiz: hepsiTopla(u => u[tekSurum ? 'w' : 'h'].k.tarihsiz), tarihsiz_yer: tarihsizler.map(([k]) => M.ulke[k]).join(', '),
    yardim_yer: Object.entries(sayim).filter(([, u]) => u.yardim).map(([k, u]) => t('yardim_say', { ad: M.ulke[k], n: u.yardim })).join(', '), kitlik: enYuksek < 5 ? M.metin.kitlik_yok : '',
  }
  $('#notlar').innerHTML = M.notlar.map(x => `<li>${x.replace(/\{(\w+)\}/g, (_, a) => typeof d[a] === 'number' ? sayi(d[a]) : d[a])}</li>`).join('')
}

/* Adres: #<bölge kodu>&yil=5&bak=wpdx&ulke=KEN. Yalnız varsayılandan ayrılan yazılır. Öteki dilin bağlantısı aynı yeri açar. */
const adres = () => [secili || '', yil !== ozet.varsayilan && `yil=${yil}`, !tekSurum && mod === 'w' && 'bak=wpdx', ulke && `ulke=${ulke}`].filter((x, i) => x || !i).join('&')
const oteki = $('#dil').getAttribute('href')
function adresYaz() { const a = adres(); history.replaceState(null, '', a ? '#' + a : location.pathname + location.search); $('#dil').href = oteki + (a ? '#' + a : '') }
function adresOku() {
  const [no, ...d] = decodeURIComponent(location.hash.slice(1)).split('&'), p = new URLSearchParams((no.includes('=') ? [no, ...d] : d).join('&'))
  yil = ozet.sinirlar[p.get('yil')] ? +p.get('yil') : ozet.varsayilan; ulke = sayim?.[p.get('ulke')] || ozet.ulkeler[p.get('ulke')] ? p.get('ulke') : null
  if (!tekSurum) mod = p.get('bak') === 'wpdx' ? 'w' : 'h'
  return karneler[no] ? no : null
}

$$('#tablo tbody tr').forEach((tr, i) => [0, 1, 2, 3].forEach(s => {
  const h = 'kn'[i] + s, td = tr.insertCell(); td.className = 'h'
  td.innerHTML = `<button type="button" class="${h}" data-h="${h}"><span></span></button>`
  td.firstChild.onclick = () => { kutu = kutu === h ? null : h; sayilariYaz(); boya() }
}))
$('.ulkeler').innerHTML = `<button type="button" data-ulke="">${M.metin.hepsi}</button>` + Object.keys(ozet.ulkeler).map(k => `<button type="button" data-ulke="${k}">${M.ulke[k]}</button>`).join('')
$('.yillar').insertAdjacentHTML('beforeend', `<span class="secim">${Object.keys(ozet.sinirlar).map(y => `<button type="button" data-yil="${y}" aria-label="${t('yil_dugme', { n: +y })}">${y}</button>`).join('')}</span>`)
$$('button[data-ulke]').forEach(b => b.onclick = () => { ulke = b.dataset.ulke || null; sayilariYaz(); git() })
$$('button[data-mod]').forEach(b => b.onclick = () => { mod = b.dataset.mod; sayilariYaz(); boya() })
$$('button[data-yil]').forEach(b => b.onclick = () => { yil = +b.dataset.yil; sayilariYaz(); boya(); if (secili) karneYaz() })

const enYeni = k => Object.values(ozet.kaynak_en_yeni).map(x => x[k]).filter(Boolean).sort().at(-1)
$('#kaynak-liste').innerHTML = `<dt>${M.metin.k_aclik}: <a href="https://fews.net/">FEWS NET</a></dt><dd>${t('k_aclik_ne', { ay: ay(Object.values(karneler)[0].aclik.baslangic) })}</dd>` +
  Object.entries(M.su).map(([k, v]) => `<dt>${M.metin.k_su}: <a href="${v.url}">${v.ad}</a></dt><dd>${v.ne} ${t('k_en_yeni', { gun: gun(enYeni(k)) })}</dd>`).join('') +
  (tekSurum ? `<dt>${M.metin.k_baska}</dt><dd>${M.metin.k_baska_ne}</dd>` : '') + `<dt>${M.metin.k_soru}</dt><dd>${M.metin.k_soru_ne}</dd><dd class="onay">${M.metin.k_onay}</dd>`
let ilk = adresOku(); secili = ilk; sayilariYaz(); secili = null

/* Harita */
const DOGU = [[29.3, -4.9], [51.6, 15]], HEPSI = [[2.2, -5.2], [51.8, 15.2]]
const map = new maplibregl.Map({
  container: 'harita', bounds: telefon ? DOGU : HEPSI, fitBoundsOptions: { padding: telefon ? 8 : 40 }, maxBounds: [[-24, -33], [64, 38]], minZoom: 2, maxZoom: 10,
  dragRotate: false, pitchWithRotate: false, touchPitch: false, cooperativeGestures: telefon, attributionControl: false, fadeDuration: 0,
  style: { version: 8, sources: {}, layers: [{ id: 'deniz', type: 'background', paint: { 'background-color': renk('deniz') } }] },
  locale: { 'NavigationControl.ZoomIn': M.metin.yakinlas, 'NavigationControl.ZoomOut': M.metin.uzaklas, 'Map.Title': M.metin.harita_ad, 'CooperativeGesturesHandler.MobileHelpText': M.metin.iki_parmak, 'CooperativeGesturesHandler.WindowsHelpText': M.metin.ctrl, 'CooperativeGesturesHandler.MacHelpText': M.metin.cmd },
})
map.touchZoomRotate.disableRotation()
map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right')

function git(sure = 900) {
  const k = ulke ? ozet.ulkeler[ulke].kutu : null
  map.fitBounds(k ? [[k[0], k[1]], [k[2], k[3]]] : HEPSI, { padding: telefon ? 12 : { top: 76, bottom: 40, left: 40, right: $('#karne').hidden ? 40 : 410 }, duration: sakin ? 0 : sure })
}

/* Çapraz çizgi deseni: "bilinmiyor" yalnız renkle anlatılmaz. */
function desen(zemin, cizgi) {
  const n = 16, c = Object.assign(document.createElement('canvas'), { width: n, height: n }), x = c.getContext('2d')
  x.fillStyle = zemin; x.fillRect(0, 0, n, n); x.strokeStyle = cizgi; x.lineWidth = 2
  for (const d of [-n, 0, n]) { x.beginPath(); x.moveTo(d - 2, n + 2); x.lineTo(d + n + 2, -2); x.stroke() }
  return x.getImageData(0, 0, n, n)
}
/* Bölgede yalnız en yeni kaydın günü durur (w: WPdx, h: hepsi, 20231230 gibi, bilinmiyorsa 0). Renk, seçilen sınıra göre o günden çıkar. */
const kriz = ['>=', ['get', 'd'], KRIZ]
function boyaRengi(m) {
  const [taze, eski] = sinirlar().map(x => +x.replaceAll('-', '')), basamak = s => ['step', ['get', m], renk(s + 2), eski, renk(s + 1), taze, renk(s + 0)]
  return ['case', kriz, basamak('k'), basamak('n')]
}

// Süzme, seçme ve üzerine gelme "durum" ile yapılır: katman yeniden kurulmaz, anında görünür.
const durum = (ad, dolu = 1) => ['case', ['boolean', ['feature-state', ad], false], dolu, 0]
const isaretle = (no, ad, deger) => no && map.getSource('bolge') && map.setFeatureState({ source: 'bolge', id: no }, { [ad]: deger })
let uzerinde = null
function uzerineGel(no) { if (no === uzerinde) return; isaretle(uzerinde, 'u', false); uzerinde = no; isaretle(no, 'u', true) }

const KATMAN = tekSurum ? ['w'] : ['w', 'h'], boyali = {}
function boya() {
  if (!map.getLayer('soluk')) return
  for (const m of KATMAN) if (boyali[m] !== yil) { boyali[m] = yil; map.setPaintProperty('renk-' + m, 'fill-color', boyaRengi(m)) }
  if (!tekSurum) for (const x of ['renk-h', 'desen-h']) map.setPaintProperty(x, 'fill-opacity', mod === 'h' ? 1 : 0)
  for (const [no, k] of Object.entries(karneler)) isaretle(no, 'g', !!kutu && (k.aclik.duzey >= KRIZ ? 'k' : 'n') + SUTUN[halBul(k)] !== kutu)
}

map.on('load', async () => {
  const [bolgeler, sinir, cevre] = await Promise.all([al('bolgeler'), al('ulke_siniri'), al('cevre')]).catch(hataGoster)
  map.addImage('k3', desen(renk('k3'), renk('k3-cizgi')), { pixelRatio: 2 }); map.addImage('n3', desen(renk('n3'), renk('n3-cizgi')), { pixelRatio: 2 })
  map.addSource('cevre', { type: 'geojson', data: cevre })
  map.addSource('sinir', { type: 'geojson', data: sinir, tolerance: .1 })
  map.addSource('bolge', { type: 'geojson', data: bolgeler, tolerance: .1, promoteId: 'no' })
  map.addLayer({ id: 'kara', type: 'fill', source: 'cevre', paint: { 'fill-color': renk('kara') } })
  map.addLayer({ id: 'kara-cizgi', type: 'line', source: 'cevre', filter: ['==', ['get', 'k'], 0], paint: { 'line-color': renk('kara-cizgi'), 'line-width': 1 } })
  // WPdx katmanı altta hep durur, kaynakların toplamı üstünde açılıp kapanır: geçiş böyle görünür.
  for (const m of KATMAN) {
    boyali[m] = yil
    const gecis = { 'fill-opacity': 1, 'fill-opacity-transition': { duration: sakin ? 0 : 700 } }
    map.addLayer({ id: 'renk-' + m, type: 'fill', source: 'bolge', filter: ['!=', ['get', m], 0], paint: { ...gecis, 'fill-antialias': false, 'fill-color': boyaRengi(m) } })
    map.addLayer({ id: 'desen-' + m, type: 'fill', source: 'bolge', filter: ['==', ['get', m], 0], paint: { ...gecis, 'fill-antialias': false, 'fill-pattern': ['case', kriz, 'k3', 'n3'] } })
  }
  map.addLayer({ id: 'soluk', type: 'fill', source: 'bolge', paint: { 'fill-color': renk('kara'), 'fill-opacity': durum('g', .9) } })
  map.addLayer({ id: 'ince', type: 'line', source: 'bolge', paint: { 'line-color': '#fff', 'line-width': ['interpolate', ['linear'], ['zoom'], 4, .15, 7, .8], 'line-opacity': .75 } })
  map.addLayer({ id: 'acil', type: 'line', source: 'bolge', filter: ['==', ['get', 'd'], 4], paint: { 'line-color': '#fff', 'line-width': ['interpolate', ['linear'], ['zoom'], 4, 1, 7, 2.6] } })
  map.addLayer({ id: 'ulke', type: 'line', source: 'sinir', paint: { 'line-color': renk('sinir'), 'line-width': ['interpolate', ['linear'], ['zoom'], 3, .8, 7, 2] } })
  map.addLayer({ id: 'uzeri', type: 'line', source: 'bolge', paint: { 'line-opacity': durum('u'), 'line-color': renk('murekkep'), 'line-width': 2 } })
  map.addLayer({ id: 'secili-dis', type: 'line', source: 'bolge', paint: { 'line-opacity': durum('s'), 'line-color': '#fff', 'line-width': 7 } })
  map.addLayer({ id: 'secili', type: 'line', source: 'bolge', paint: { 'line-opacity': durum('s'), 'line-color': renk('murekkep'), 'line-width': 3 } })
  const disi = M.metin.kapsam_disi.replace(' ', '<br>')
  for (const [ad, x, y, dis] of [[M.ulke.NGA, 7.9, 9.3], [M.ulke.ETH, 39.4, 9.2], [M.ulke.SOM, 46.3, 5.1], [M.ulke.KEN, 37.6, .4], [M.ulke.UGA, 32.4, 1.6], [disi, 20.5, 6.6, 1], [disi, 30.6, 11.5, 1], [disi, 33.3, -4.1, 1]]) {
    const e = document.createElement('div'); e.className = 'ulke-adi' + (dis ? ' dis' : ''); e.innerHTML = ad
    new maplibregl.Marker({ element: e }).setLngLat([x, y]).addTo(map)
  }
  $('#yukleniyor').remove(); boya()

  const altinda = p => map.queryRenderedFeatures(p, { layers: ['renk-w', 'desen-w'] })[0]?.properties.no
  map.on('click', e => { const no = altinda(e.point); if (no) { karneAc(no); acikYereAl(e) } else karneKapat() })
  if (matchMedia('(hover:hover)').matches) {
    const ip = $('#ipucu')
    map.on('mousemove', e => {
      const no = altinda(e.point), kara = !no && map.queryRenderedFeatures(e.point, { layers: ['kara'] }).length
      map.getCanvas().style.cursor = no ? 'pointer' : ''; uzerineGel(no)
      ip.hidden = !no && !kara; if (ip.hidden) return
      ip.textContent = no ? `${karneler[no].ad}, ${M.ulke[karneler[no].ulke]}` : M.metin.kapsam_disi_uzun
      const kutu = $('#harita').getBoundingClientRect(), saga = e.point.x > kutu.width - 240
      ip.style.cssText = saga ? `right:${kutu.width - e.point.x + 14}px;top:${e.point.y + 14}px` : `left:${e.point.x + 14}px;top:${e.point.y + 14}px`
    })
    map.on('mouseout', () => { ip.hidden = true; uzerineGel(null) })
  }
  for (const f of bolgeler.features) yerler[f.properties.no] = f.geometry
  if (ilk) { karneAc(ilk, false); bolgeyeGit(ilk, 0) } else if (ulke) git(0)
  addEventListener('hashchange', () => { const no = adresOku(); if (!no) karneKapat(); else secili = no; sayilariYaz(); boya(); if (no) { secili = null; karneAc(no); bolgeyeGit(no) } else git() })
  document.documentElement.dataset.hazir = '1'
})

/* Karne tıklanan bölgenin üstünü örtmesin: telefonda alttan, geniş ekranda sağdan açılıyor. */
function acikYereAl(e) {
  const h = $('#harita').getBoundingClientRect(), sure = sakin ? 0 : 500
  if (telefon) {
    const acik = innerHeight - $('#karne').offsetHeight, ust = h.top - $('.harita-alani').getBoundingClientRect().top
    $('.harita-alani').scrollIntoView({ behavior: sakin ? 'instant' : 'smooth' })
    map.easeTo({ center: e.lngLat, offset: [0, (acik - ust) / 2 - h.height / 2], duration: sure })
  } else if (e.point.x > h.width - 430) map.panBy([e.point.x - h.width + 480, 0], { duration: sure })
}

/* Adresle açılan bölge: haritada ortaya gelir, karnenin altında kalmaz. */
const yerler = {}
function bolgeyeGit(no, sure = 900) {
  const n = yerler[no].coordinates.flat(yerler[no].type === 'Polygon' ? 1 : 2), x = n.map(a => a[0]), y = n.map(a => a[1]), k = [[Math.min(...x), Math.min(...y)], [Math.max(...x), Math.max(...y)]]
  if (!telefon) return map.fitBounds(k, { padding: { top: 90, bottom: 50, left: 50, right: 430 }, maxZoom: 7.5, duration: sakin ? 0 : sure })
  const h = $('#harita').getBoundingClientRect(), ust = h.top - $('.harita-alani').getBoundingClientRect().top, acik = Math.max(120, innerHeight - $('#karne').offsetHeight - ust), c = map.cameraForBounds(k, { padding: 20, maxZoom: 6.5 })
  $('.harita-alani').scrollIntoView({ behavior: 'instant' }); map.easeTo({ center: c.center, zoom: Math.max(4, c.zoom - 1), offset: [0, acik / 2 - h.height / 2], duration: sakin ? 0 : sure })
}

/* Karne */
function karneAc(no, odak = true) {
  isaretle(secili, 's', false); secili = no; isaretle(no, 's', true); $('#ipucu').hidden = true
  karneYaz(); const a = $('#karne'); a.hidden = false; a.scrollTop = 0; if (odak) a.focus({ preventScroll: true }); adresYaz()
}
function karneYaz() {
  const k = karneler[secili], krizde = k.aclik.duzey >= KRIZ, kod = h => (krizde ? 'k' : 'n') + SUTUN[h], hw = halBul(k, 'w'), hh = tekSurum ? hw : halBul(k, 'h'), S = M.su
  const bas = h => M.metin[krizde ? (h === 'taze' ? 'h_kriz_taze' : 'h_kor') : (h === 'taze' ? 'h_alti_taze' : 'h_alti')], halYazi = h => t('hal_' + h)
  const dolu = Object.keys(k.su).filter(a => k.su[a].kayit), wk = k.su.wpdx.kurum, tek = dolu.map(a => S[a].kurum).find(Boolean)
  const kurum = [wk ? t('kurum_wpdx', { n: wk }) : tek ? t('kurum_tek', { ad: tek }) : '', ...dolu.map(a => (wk || tek ? S[a].kurum_yok : S[a].kurum_yok_tek) || '')].filter(Boolean)
  const adet = s => !s.kayit ? M.metin.t_yok : s.kuyu ? t('t_kuyu', { n: s.kuyu, kayit: s.kayit }) : sayi(s.kayit)
  const satir = (ad, s) => `<tr><th scope="row">${S[ad].ad}</th><td>${adet(s)}</td><td>${s.kayit ? `<i class="hal k${SUTUN[hal(s, sinirlar())]}"></i>${s.en_yeni ? gun(s.en_yeni) : M.metin.t_tarihsiz}` : ''}</td></tr>`
  const hukum = tekSurum ? t('b_wpdx', { hal: halYazi(hw) }) : t(tekKaynak(k.ulke) ? 'b_tek' : 'b_birlikte', { hal: halYazi(hh) })
  $('#karne').innerHTML = `<button type="button" class="kapat" aria-label="${M.metin.karne_kapat}">×</button>
    <h2>${kacis(k.ad)}</h2><p class="yer">${kacis([k.ust, M.ulke[k.ulke]].filter(Boolean).join(', '))}</p>${k.kusak ? `<p class="kusak">${t('karne_kusak', { ad: kacis(k.kusak) })}</p>` : ''}
    <div class="hukum"><i class="${kod(hh)}"></i><p><b>${bas(hh)}</b><br>${hukum}</p>
    ${tekSurum || tekKaynak(k.ulke) ? '' : `<i class="${kod(hw)}"></i><p>${t('b_wpdx', { hal: halYazi(hw) })}</p>`}</div>
    <h3>${M.metin.duzey_baslik}</h3>
    <ol class="duzey" style="list-style:none;padding:0;margin-bottom:0">${[1, 2, 3, 4, 5].map(d => `<li${d === k.aclik.duzey ? ' class="su" aria-current="true"' : ''}>${d}<br>${M.metin['duzey_' + d]}</li>`).join('')}</ol>
    <p class="k">${t('duzey_kaynak', { ay: ay(k.aclik.baslangic) })}</p>
    ${k.aclik.yardim_dahil ? `<p class="yardim">${M.metin.yardim}</p>` : ''}
    <h3>${M.metin.su_baslik}</h3>
    <table><thead><tr><th scope="col">${M.metin.t_kaynak}</th><th scope="col">${M.metin.t_kayit}</th><th scope="col">${M.metin.t_en_yeni}</th></tr></thead><tbody>${Object.entries(k.su).map(([ad, s]) => satir(ad, s)).join('')}</tbody></table>
    <p class="k">${[...(kurum.length ? kurum : [M.metin.kurum_yok]), ...dolu.map(a => S[a].karne_notu).filter(Boolean)].join(' ')}</p>
    ${!tekSurum && yalnizToplu(k, sinirlar()) ? `<p class="yardim">${t('karne_toplu', { en_az: ozet.toplu_en_az })}</p>` : ''}
    ${k.sinir_otesi ? `<p class="yardim">${t('karne_otesi', { n: k.sinir_otesi.kuyu, gun: gun(k.sinir_otesi.en_yeni) })}</p>` : ''}
    <p class="uyari">${M.metin.karne_uyari}</p>`
  $('#karne .kapat').onclick = karneKapat
}
function karneKapat() {
  if (!secili) return
  isaretle(secili, 's', false); secili = null; $('#karne').hidden = true; adresYaz()
}
addEventListener('keydown', e => e.key === 'Escape' && karneKapat())
window.haritaDeneme = map
