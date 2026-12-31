"""Gerçek kornokta veritabanı, salt okunur. Kapı aşılsa bile arkadaki ikinci kilit duruyor mu. Veritabanı kapalıysa atlanır."""
import psycopg
import pytest

from ekip import vt as v
from ekip.sqlkapi import GORUNUMLER


@pytest.fixture
def vt(klasor):
    b = v.Vt("kornokta", "test")
    try:
        b._baglan()
    except v.VtKapali as h:
        pytest.skip(str(h))
    yield b
    b.kapat()


@pytest.mark.parametrize("sql", ["CREATE TABLE deneme_ajan (a int)", "CREATE TEMP TABLE deneme_ajan (a int)", "DELETE FROM hazir.bolge_ozet", "UPDATE hazir.su_kaydi SET il = il", "SELECT * FROM ham.wpdx LIMIT 1"])
def test_kullanicinin_yetkisi_yok(vt, sql):
    with pytest.raises((psycopg.errors.InsufficientPrivilege, psycopg.errors.ReadOnlySqlTransaction, psycopg.errors.ObjectNotInPrerequisiteState,
                        psycopg.errors.UndefinedTable, psycopg.errors.WrongObjectType, psycopg.errors.FeatureNotSupported)):
        vt._c.execute(sql)


def test_gorunumler_ve_kontroller_veritabaniyla_uyumlu(vt):
    from ekip import denetci
    assert set(v.sema(vt)) | {"sozluk", "veri_uyarisi"} == set(GORUNUMLER)      # veri_uyarisi henüz kurulmamış olabilir
    k = v.Kapsam()
    for konu, plan in denetci.KONTROLLER.items():
        for gorunum, _, kontroller in [*plan, *([denetci.IPC, denetci.SU_FIYATI] if konu == "fiyat" else [])]:
            denetci._bak(vt, konu, gorunum, kontroller, k, v.olcu_gunu(vt), "")


def test_gercek_satir_ve_sure_siniri(vt):
    s = vt.calistir("SELECT bolge_adi FROM bolge_ozet", "model", 200)
    assert len(s.satirlar) == 200 and s.kesildi
    with pytest.raises(v.VtHatasi, match="saniyede bitmedi"):
        vt.calistir("SELECT count(*) FROM pazar_fiyati a, pazar_fiyati b, pazar_fiyati c", "model", sure=0.3)
