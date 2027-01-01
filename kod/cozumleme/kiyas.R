# Sitedeki kıyasın sınaması: krizdeki bölgelerin su kaydı ötekilerden gerçekten geride mi, yoksa fark ülkeden mi geliyor?
# Rscript kod/cozumleme/kiyas.R [tablo.csv]      çıktı: kod/cozumleme/sonuc.txt
#
# İki açık R paketini kullanır, kodları bu depoya kopyalanmaz (izinleri ayrı, PolyForm Noncommercial 1.0.0):
#   remotes::install_github("FlyerFukas/categorical-data-analysis")   # kategorik: odds oranı, varsayım denetimi
#   remotes::install_github("FlyerFukas/nonparametric-tests")         # Mann-Whitney
# Paket kurulu değilse STATDEPO ortam değişkenindeki klasörde duran kopyanın R/ dosyaları okunur.
yukle <- function(paket, depo) {
  if (requireNamespace(paket, quietly = TRUE)) return(asNamespace(paket))
  y <- file.path(Sys.getenv("STATDEPO"), depo, "R"); if (!dir.exists(y)) stop("Önce kur: remotes::install_github(\"FlyerFukas/", depo, "\")")
  e <- new.env(); for (f in list.files(y, "[.]R$", full.names = TRUE)) sys.source(f, e); e
}
kat <- yukle("kategorik", "categorical-data-analysis"); par <- yukle(Sys.getenv("PARAMPAKET", "parametrikolmayan"), "nonparametric-tests")
tablo <- commandArgs(TRUE); tablo <- if (length(tablo)) tablo[1] else "yayin/izinli/indir/blind-spot-regions.csv"
d <- read.csv(tablo, fileEncoding = "UTF-8-BOM", na.strings = "")
d$kriz <- d$hunger_phase >= 3; gun <- as.Date(d$data_date[1]); son <- as.Date(d$wpdx_latest_record)
sinir <- seq(gun, length.out = 2, by = "-10 years")[2]; d$kayit10 <- !is.na(son) & son >= sinir; d$yas <- as.numeric(gun - son) / 365.2425; d$agir <- d$drought_spei12 <= -1.5
ulke <- c("KEN", "ETH", "UGA", "NGA")   # Somali'nin WPdx'te hiç kaydı yok, oran hesaplanamaz

sink("kod/cozumleme/sonuc.txt")
cat("KIYAS SINAMASI, veri günü", format(gun), "\nBölge bir örneklem değil, beş ülkenin bütün bölgeleridir. Komşu bölgeler birbirine benzediği için p değerleri\nolduğundan küçük çıkar: yönü ve büyüklüğü okuyun, p'yi kanıt saymayın. Neden-sonuç göstermez.\n")
iki <- function(x, y) unclass(table(factor(x, c(TRUE, FALSE), c("krizde", "altinda")), factor(y, c(TRUE, FALSE), c("var", "yok"))))
satir <- function(ad, tb) {
  o <- kat$odds_orani(tb); g <- o$guven_araligi
  cat(sprintf("%-22s krizde %%%-4.0f altında %%%-4.0f odds oranı %.2f  [%.2f, %.2f]\n", ad, 100 * tb[1, 1] / sum(tb[1, ]), 100 * tb[2, 1] / sum(tb[2, ]), o$deger, g[1], g[2]))
}
for (s in list(c("kayit10", "1) SON 10 YILDAN WPdx KAYDI OLAN BÖLGELER (1'den küçük: krizde daha az)"), c("agir", "2) EKİM 2025 - EYLÜL 2026 ARASI AĞIR KURAK GEÇEN BÖLGELER (1'den büyük: krizde daha çok; Nijerya'nın değeri yok)"))) {
  cat("\n", s[2], "\n", sep = ""); x <- d[!is.na(d[[s[1]]]), ]
  satir(if (s[1] == "agir") "Dört ülke" else "Beş ülke", iki(x$kriz, x[[s[1]]])); u2 <- if (s[1] == "agir") c("KEN", "ETH", "UGA", "SOM") else ulke; if (s[1] != "agir") satir("Somali hariç", iki(x$kriz[x$country_code %in% u2], x[[s[1]]][x$country_code %in% u2]))
  for (u in u2) satir(u, iki(x$kriz[x$country_code == u], x[[s[1]]][x$country_code == u]))
  y <- x[x$country_code %in% u2, ]; m <- mantelhaen.test(table(y$kriz, y[[s[1]]], y$country_code))
  cat(sprintf("Ülke sabit tutulunca (Mantel-Haenszel) ortak odds oranı %.2f  [%.2f, %.2f]\n", m$estimate, m$conf.int[1], m$conf.int[2]))
}
cat("\n3) KAYDI OLAN BÖLGELERDE EN YENİ KAYDIN YAŞI, ortanca yıl (Mann-Whitney)\n")
for (u in ulke) { a <- d$yas[d$country_code == u & d$kriz & !is.na(d$yas)]; b <- d$yas[d$country_code == u & !d$kriz & !is.na(d$yas)]; w <- par$mann_whitney(a, b)
  cat(sprintf("%-22s krizde %.1f  altında %.1f  p = %.3g\n", u, median(a), median(b), w$p)) }
cat("\n4) ÜÇÜ BİR ARADA: açlık krizde, 12 ay ağır kurak, WPdx'te hiç kayıt yok (Nijerya'nın kuraklık değeri yok)\n")
n <- function(i) sprintf("%d bölge, %.1f milyon kişi", sum(i), sum(d$population_estimate[i], na.rm = TRUE) / 1e6); a <- d$agir %in% TRUE
cat("açlık krizde:", n(d$kriz), "\n+ ağır kurak:", n(d$kriz & a), "\n+ hiç kayıt yok:", n(d$kriz & a & d$wpdx_records == 0), "\n  Somali'de:", n(d$kriz & a & d$wpdx_records == 0 & d$country_code == "SOM"), "\n")
for (e in c(-1.4, -1.6)) cat("  eşik", e, "olsaydı:", n(d$kriz & (d$drought_spei12 <= e) %in% TRUE & d$wpdx_records == 0), "\n")
sink()
