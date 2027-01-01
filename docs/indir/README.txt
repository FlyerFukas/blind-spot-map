BLIND SPOT MAP: DOWNLOADED FILES

Each row of the table is one area. It gives the hunger phase, the number of WPdx records, the date of the latest one and the estimated population. The columns are explained below.
Please credit the sources when you use the data. Hunger phases and area boundaries come from FEWS NET (https://fews.net/), water points from WPdx and population from GHS-POP R2023A (https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE) (European Commission JRC, CC BY 4.0), which we added up by area. Drought values are derived from Copernicus ERA5-Drought data and were transferred to the areas with geoBoundaries (https://www.geoboundaries.org/) district boundaries; they contain modified Copernicus information, and neither the European Commission nor ECMWF is responsible for this use. Boundaries for Ethiopia come from Open Africa and Code for Ethiopia, licence ODbL 1.0. The WPdx columns must be shared under the same licence (CC BY-SA 4.0). The boundaries are simplified, so they are not suitable for measurement. The text on this page is our own and is shared under CC BY-NC 4.0: you may use it with credit, for non-commercial purposes.
None of these organisations has endorsed or supported this map.
No record does not mean no water. And where an area below crisis has no information, we cannot say that all is well there.

COLUMNS: blind-spot-regions.csv, blind-spot-regions.geojson
  area_id: FEWS NET area code. Add it to the page address after # to open that area.
  country_code: Three-letter ISO country code.
  country: Country name.
  area_name: Area name, usually a district.
  admin_areas: Larger administrative areas it belongs to.
  livelihood_zone: Livelihood zone. Empty for Ethiopia, where the file does not give it.
  hunger_phase: Hunger phase, 1 to 5. 3 is crisis, 4 is emergency. Current conditions, not a projection.
  hunger_from: First day the phase applies to.
  hunger_to: Last day the phase applies to.
  phase_includes_aid: true if the phase takes food aid into account. Not directly comparable with the others.
  wpdx_records: Number of WPdx records in the area. 0 means no record was found, not that there is no water.
  wpdx_latest_record: Date of the latest WPdx record. Empty if there is none.
  wpdx_organisations: Number of reporting organisations, by the names given in WPdx.
  wpdx_status_3y: Status with the 3-year limit: fresh, old (3-5 years), very_old (over 5 years), no_record, undated.
  population_estimate: Estimated number of people living in the area (GHS-POP R2023A). Given as an unrounded whole number, but it is still an estimate; the page shows it rounded. Not the number of people who are hungry or lack water. Empty means not known, 0 means the estimate shows no one there.
  population_year: Year of the population estimate. A projection, not a count.
  population_unreliable: true if the area is smaller than 25 square kilometres, mostly towns: the population estimate is not reliable.
  drought_spei12: Drought value for 12 months (SPEI-12): negative is dry, positive is wet. -1.5 and below counts as severe or extreme drought. District values were transferred to areas by share of land. It does not measure crop loss. Empty means not known. Nigeria is left empty, because its values do not agree with independent rainfall data.
  drought_month: The month in which the 12 months of the drought value end.
  data_date: The age of each record is counted back from this day.
  source: Source credit.


KÖR NOKTA HARİTASI: İNDİRİLEN DOSYALAR

Tabloda her bölge bir satırdır. Satırda açlık düzeyi, WPdx'teki kayıt sayısı, en yeni kaydın tarihi ve nüfus tahmini yer alır. Sütun adları İngilizcedir, açıklamaları aşağıdadır.
Veriyi kullanırken kaynakları belirtin. Açlık düzeyi ve bölge sınırları FEWS NET (https://fews.net/)'ten, su noktaları WPdx'ten, nüfus GHS-POP R2023A (https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE)'dan (Avrupa Komisyonu JRC, CC BY 4.0) alındı; nüfusu bölgelere göre biz topladık. Kuraklık değeri Copernicus'un ERA5-Drought verisinden türetildi, geoBoundaries (https://www.geoboundaries.org/) ilçe sınırlarıyla bölgelere aktarıldı; değiştirilmiş Copernicus bilgisi içerir, Avrupa Komisyonu ile ECMWF bu kullanımdan sorumlu değildir. Etiyopya sınırları Open Africa ve Code for Ethiopia'dan, izni ODbL 1.0. WPdx'ten gelen sütunlar aynı izinle paylaşılmalıdır (CC BY-SA 4.0). Sınırlar sadeleştirildiği için ölçüm yapmaya uygun değildir. Bu sayfanın metinleri bize aittir ve CC BY-NC 4.0 ile paylaşılır: adımızı yazarak, ticari olmayan amaçla kullanabilirsiniz.
Bu kurumların hiçbiri bu haritayı onaylamış ya da desteklemiş değildir.
Kayıt olmaması su yok demek değildir. Krizin altındaki bir yerde bilgi yoksa orada sorun olmadığını da söyleyemeyiz.

SÜTUNLAR: blind-spot-regions.csv, blind-spot-regions.geojson
  area_id: FEWS NET bölge kodu. Sayfa adresinin sonuna # ile eklenince o bölge açılır.
  country_code: Ülke kodu, üç harf (ISO).
  country: Ülke adı, İngilizce.
  area_name: Bölge adı, çoğunlukla ilçe.
  admin_areas: Bölgenin bağlı olduğu il ve üstü.
  livelihood_zone: Geçim bölgesi. Etiyopya dosyasında yok, boş.
  hunger_phase: Açlık düzeyi, 1 ile 5 arası. 3 kriz, 4 acil durum. Gözlem, tahmin değil.
  hunger_from: Düzeyin geçerli olduğu ilk gün.
  hunger_to: Düzeyin geçerli olduğu son gün.
  phase_includes_aid: true ise düzey dağıtılan yardım hesaba katılarak verilmiş, ötekilerle doğrudan kıyaslanmaz.
  wpdx_records: Bölgeye düşen WPdx kaydı sayısı. 0, kayıt bulunamadı demektir, su yok demek değildir.
  wpdx_latest_record: En yeni WPdx kaydının tarihi. Kayıt yoksa boş.
  wpdx_organisations: Kaydı bildiren kurum sayısı, WPdx'te yazan adlara göre.
  wpdx_status_3y: Kaydın hali, 3 yıl sınırıyla: fresh (taze), old (3-5 yıl), very_old (5 yıldan eski), no_record (kayıt yok), undated (tarihsiz).
  population_estimate: Bölgede yaşayan kişi sayısı, tahmin (GHS-POP R2023A). Dosyada yuvarlanmamış tam sayı olarak yer alır, ancak bir tahmindir; sayfada yuvarlanarak gösterilir. Aç ya da susuz kişi sayısı değildir. Boşsa bilinmiyor, 0 ise tahminde yaşayan görünmüyor.
  population_year: Nüfus tahmininin yılı. Gözlem değil, ileriye dönük hesap.
  population_unreliable: true ise bölge 25 kilometrekareden küçük, çoğu kasaba: nüfus tahmini güvenilir değildir.
  drought_spei12: 12 ayın kuraklık değeri (SPEI-12): eksi kurak, artı yağışlı. -1,5 ve altı ağır ya da aşırı kurak sayılır. İlçe düzeyindeki değer bölgeye alan payıyla aktarıldı. Ürün kaybını ölçmez. Boşsa bilinmiyor. Nijerya boş bırakıldı, değerleri bağımsız yağış verisiyle uyuşmuyor.
  drought_month: Kuraklık değerindeki 12 ayın bittiği ay.
  data_date: Kayıtların yaşı bu tarihe göre hesaplandı.
  source: Kaynak yazısı.