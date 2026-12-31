-- IPC: ayrı katman, başka tabloya birleşmez. Dönemler ayrı durur. "3+" zaten 3, 4 ve 5'in toplamı, bir daha toplanmaz. Dağılımı yazılmamış alanda 1-5 boş kalır.
INSERT INTO temiz.ipc
SELECT ulke, to_date("Date of analysis", 'Mon YYYY'), "Level 1", "Area", temiz.cevir("Validity period", '{"current": "şimdiki", "first projection": "birinci tahmin", "second projection": "ikinci tahmin"}', 'IPC dönemi'), "From"::date, "To"::date,
  max(n) FILTER (WHERE "Phase" = 'all'), max(n) FILTER (WHERE "Phase" = '1'), max(n) FILTER (WHERE "Phase" = '2'), max(n) FILTER (WHERE "Phase" = '3'), max(n) FILTER (WHERE "Phase" = '4'), max(n) FILTER (WHERE "Phase" = '5'),
  max(n) FILTER (WHERE "Phase" = '3+'), max("Percentage"::temiz.sayi) FILTER (WHERE "Phase" = '3+'), h.izin::temiz.izin
FROM (SELECT *, "Number"::numeric::bigint n FROM ham.ipc) h JOIN temiz.ulke u ON u.kod = h.ulke WHERE NOT u.kullanma ? 'ipc' GROUP BY 1, 2, 3, 4, 5, 6, 7, h.izin;
