-- Açlık (FEWS NET): gözlem ve tahminler ayrı satırda, karışmaz. Yardım hesaba katılmış düzey işaretli. Kamplar ayrı.
INSERT INTO temiz.aclik
SELECT ulke, fnid, geographic_unit_full_name, unit_type = 'idp_camp', temiz.cevir(scenario, '{"CS": "gözlem", "ML1": "yakın tahmin", "ML2": "uzak tahmin"}', 'FEWS NET senaryosu')::temiz.aclik_turu,
  date_trunc('month', reporting_date::date), projection_start::date, projection_end::date, value::numeric::smallint, is_allowing_for_assistance::boolean, source_organization, izin::temiz.izin
FROM ham.fews_aclik
WHERE (unit_type LIKE 'fsc%' OR unit_type = 'idp_camp') AND scenario <> 'ML' AND value IS NOT NULL AND value::numeric NOT IN (88, 99);   -- ML yalnız ülke geneli satırlarında
