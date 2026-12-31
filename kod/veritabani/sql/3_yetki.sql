-- Yetki: kornokta_ajan yalnız hazir görünümlerini okur. Kilit veritabanı iznidir, salt-okuma ayarı yalnız ikinci kapıdır (ajan onu kendi oturumunda kapatabilir).
-- PostgreSQL herkese (PUBLIC) baştan bağlanma, geçici tablo, public şeması ve bütün işlevler için izin verir. Hepsi geri alınır.
-- İzinler veritabanının adına değil kendisine bağlıdır, <ad>_yeni asıl ada çevrilince değişmez.

-- Rol: hiçbir ayrıcalık, hiçbir üyelik.
ALTER ROLE kornokta_ajan NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT LOGIN CONNECTION LIMIT 10;
DO $$ DECLARE r text; BEGIN FOR r IN SELECT m.roleid::regrole::text FROM pg_auth_members m WHERE m.member = 'kornokta_ajan'::regrole LOOP EXECUTE format('REVOKE %s FROM kornokta_ajan', r); END LOOP; END $$;
ALTER ROLE kornokta_ajan SET search_path = hazir;                  -- görünüm adı tek başına yazılabilsin
ALTER ROLE kornokta_ajan SET default_transaction_read_only = on;
ALTER ROLE kornokta_ajan SET statement_timeout = '30s';
ALTER ROLE kornokta_ajan SET idle_in_transaction_session_timeout = '60s';

-- Bağlanma: bu kaptaki hiçbir veritabanına herkes bağlanamaz, ajan yalnız kurulan veritabanına bağlanır. Geçici tablo izni verilmez.
DO $$ DECLARE d text; BEGIN
  FOR d IN SELECT datname FROM pg_database WHERE datname <> 'template0' LOOP EXECUTE format('REVOKE ALL ON DATABASE %I FROM PUBLIC', d); END LOOP;
  EXECUTE format('REVOKE ALL ON DATABASE %I FROM kornokta_ajan', current_database());
  EXECUTE format('GRANT CONNECT ON DATABASE %I TO kornokta_ajan', current_database());
END $$;

-- Şemalar: PostGIS'in tabloları (spatial_ref_sys, geometry_columns, geography_columns) ve işlevleri public şemasındadır, o da kapanır.
REVOKE ALL ON SCHEMA public, ham, temiz, hazir_tablo, hazir FROM PUBLIC, kornokta_ajan;
REVOKE ALL ON ALL TABLES IN SCHEMA public, ham, temiz, hazir_tablo, hazir FROM PUBLIC, kornokta_ajan;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public, ham, temiz, hazir_tablo, hazir FROM PUBLIC, kornokta_ajan;
REVOKE ALL ON ALL ROUTINES IN SCHEMA public, ham, temiz, hazir_tablo, hazir FROM PUBLIC, kornokta_ajan;
REVOKE USAGE ON LANGUAGE plpgsql, sql FROM PUBLIC;                  -- DO bloğu ve işlev yazma

-- Büyük nesne (lo_create, lo_from_bytea...) tablo izni istemeden veritabanına yazar, o da kapanır.
DO $$ DECLARE f text; BEGIN FOR f IN SELECT oid::regprocedure::text FROM pg_proc WHERE pronamespace = 'pg_catalog'::regnamespace AND proname ~ '^(lo_|loread$|lowrite$)' LOOP EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f); END LOOP; END $$;

GRANT USAGE ON SCHEMA hazir TO kornokta_ajan;
GRANT SELECT ON ALL TABLES IN SCHEMA hazir TO kornokta_ajan;
