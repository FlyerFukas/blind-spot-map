"""SQL'in kod kapısı. Sorguyu model yazar, bu dosya denetler. Veritabanına bağlanmaz.

Geçen tek şey: hazir görünümlerinden okuyan tek SELECT. Yasak listesi değil izin listesi kullanılır: tanınmayan işlev,
tablo ya da deyim reddedilir. Çalıştırılan metin modelin yazdığı değil, denetlenen ağaçtan yeniden üretilendir.
Bunun arkasında ikinci kilit var: kornokta_ajan kullanıcısının yazma ve ham tablo yetkisi yok.
"""
import logging
import re
from dataclasses import dataclass

import sqlglot
from sqlglot import exp

logging.getLogger("sqlglot").setLevel(logging.ERROR)

GORUNUMLER = frozenset({"bolge_ozet", "veri_durumu", "su_kaydi", "aktarma", "kuraklik_aylik", "ilce_kuraklik", "pazar_fiyati", "su_fiyati",
                        "ipc_aclik", "kaynak_durumu", "sozluk", "veri_uyarisi"})
EN_UZUN = 4000


class SqlReddi(ValueError):
    """Sorgu kapıdan geçmedi. Mesaj modele geri verilir, sorguyu düzeltsin diye."""


def _siniflar(adlar: str) -> tuple:
    return tuple(getattr(exp, a) for a in adlar.split() if hasattr(exp, a))


ISLEVLER = _siniflar("""Count CountIf Sum Avg Min Max Round Abs Ceil Floor Coalesce Nullif Greatest Least Case If Cast Extract TimestampTrunc DateTrunc
    TimeToStr Upper Lower Initcap Concat ConcatWs GroupConcat ArrayAgg Length Trim Substring Left Right Replace StrPosition RowNumber Rank DenseRank Lag Lead
    FirstValue LastValue PercentileCont PercentileDisc Median Stddev StddevSamp StddevPop LogicalAnd LogicalOr And Or Xor Exists DPipe Date StrToDate ToChar
    Year Month Day Mod Sign Power Sqrt Mode""")
YASAK = _siniflar("""Insert Update Delete Merge Create Drop Alter Command Copy Into Lock Set Use Transaction Commit Rollback Grant Revoke Pragma TruncateTable
    Parameter Placeholder SessionParameter Operator Values Describe Show Analyze Execute Kill Attach Detach LoadData Export Cache Uncache Refresh Comment""")
TURLER = {"INT", "BIGINT", "SMALLINT", "DECIMAL", "FLOAT", "DOUBLE", "TEXT", "VARCHAR", "CHAR", "DATE", "BOOLEAN", "TIMESTAMP", "TIMESTAMPTZ", "INTERVAL"}
BUGUN = _siniflar("CurrentDate CurrentTimestamp CurrentTime CurrentDatetime Localtime Localtimestamp")


# Görünümde bir değer seçilince yanında gösterilecekler
ESLIK = {
    "pazar_fiyati": {s: ["pazar", "urun", "tur", "kaynak", "ay", "fiyat", "para", "birim"] for s in ("fiyat", "yillik_degisim", "gecen_yil_fiyati")},
    "bolge_ozet": {"fiyat_kg": ["fiyat_para", "fiyat_ayi", "fiyat_urunu"], "aclik_duzeyi": ["gozlem_ayi"], "spei3": ["kuraklik_ayi"], "spei12": ["kuraklik_ayi"]},
    "kuraklik_aylik": {s: ["ay"] for s in ("spei3", "spei12", "yagis_mm", "sicaklik_c")},
    "su_fiyati": {s: ["ceyrek_adi"] for s in ("fiyat_dolar_200l", "yillik_degisim", "ceyreklik_degisim")},
}


@dataclass
class Temiz:
    """Kapıdan geçmiş sorgu."""
    agac: exp.Expression
    gorunumler: set[str]

    @property
    def metin(self) -> str:
        return self.agac.sql(dialect="postgres", comments=False)

    @property
    def sutunlar(self) -> set[str]:
        return {c.name.lower() for c in self.agac.find_all(exp.Column)}

    @property
    def yildiz(self) -> bool:
        """SELECT * var mı. count(*) sayılmaz."""
        return any(isinstance(y.parent, exp.Select) for y in self.agac.find_all(exp.Star))

    def esitlikler(self):
        """sutun = 'yazı' ve sutun IN ('yazı', ...) çiftleri: (sütun adı, yazı düğümü)."""
        for d in self.agac.find_all(exp.EQ, exp.NEQ, exp.In):
            if isinstance(d, exp.In):
                sol, sag = d.this, d.expressions
            else:
                sol, sag = (d.this, [d.expression]) if isinstance(d.this, exp.Column) else (d.expression, [d.this])
            if isinstance(sol, exp.Column):
                yield from ((sol.name.lower(), y) for y in sag if isinstance(y, exp.Literal) and y.is_string)

    @property
    def sinir(self) -> int | None:
        """En dıştaki LIMIT."""
        s = self.agac.args.get("limit")
        return int(s.expression.name) if s is not None and isinstance(s.expression, exp.Literal) and s.expression.name.isdigit() else None

    @property
    def satir_sayiyor(self) -> bool:
        """count(*) ya da DISTINCT'siz count(bolge_no) var mı."""
        return any(isinstance(c.this, exp.Star) or isinstance(c.this, exp.Column) and c.this.name.lower() in ("bolge_no", "bolge_adi", "pazar") for c in self.agac.find_all(exp.Count))

    @property
    def ustu_alinan(self) -> set[str]:
        """max, min ya da avg içine konan sütunlar."""
        return {c.name.lower() for f in self.agac.find_all(exp.Max, exp.Min, exp.Avg) for c in f.find_all(exp.Column)}

    @property
    def ustu_suzgecli(self) -> bool:
        """max, min ve avg'lerin hepsi FILTER ile tek satıra indirilmiş mi: iki yeri yan yana sütun yapmanın yolu."""
        return all(isinstance(f.parent, exp.Filter) for f in self.agac.find_all(exp.Max, exp.Min, exp.Avg))

    def elle_yazilan(self) -> set[str]:
        """Değeri veriden gelmeyen sütunlar: 5 AS sayi, NULL AS ay."""
        return {a.alias for a in self.agac.find_all(exp.Alias) if isinstance(a.parent, exp.Select) and not a.this.find(exp.Column, exp.Count, exp.Subquery)}

    @property
    def sirali(self) -> bool:
        return self.agac.args.get("order") is not None

    def _duz_sec(self) -> bool:
        """Tek görünümden satır seçen sorgu: gruplama, birleştirme, hesap fonksiyonu yok."""
        a = self.agac
        return (isinstance(a, exp.Select) and len(self.gorunumler) == 1 and not any(a.args.get(x) for x in ("group", "distinct", "joins", "with", "with_"))
                and not a.find(exp.AggFunc) and not a.find(exp.Subquery) and not self.yildiz)

    def eslik_ekle(self):
        """Değerin yanında okunması gereken sütunu (ay, para, sıralama ölçüsü) seçime ekler. Satırlar ve sıra değişmez."""
        if not self._duz_sec():
            return
        secili = {c.name.lower() for s in self.agac.selects for c in s.find_all(exp.Column)}
        takma = {s.alias.lower() for s in self.agac.selects if s.alias}
        sira = [c.name.lower() for o in (self.agac.args["order"].expressions if self.sirali else []) for c in o.find_all(exp.Column)]
        istenen = [c for c in sira if c not in takma]
        for sutun, esler in ESLIK.get(next(iter(self.gorunumler)), {}).items():
            if sutun in secili or sutun in istenen:
                istenen += esler
        for c in dict.fromkeys(istenen):
            if c not in secili and c not in takma:
                self.agac.select(exp.column(c), copy=False)

    def esitleriyle(self) -> str:
        """Sıralı LIMIT n: n'inciyle eşit olanlar da gelir. "En yüksek hangisi" sorusunda eşitlerden biri tek cevap gibi sunulmasın."""
        if not (self.sirali and self.sinir) or self.agac.args.get("offset"):
            return self.metin
        a = self.agac.copy()
        a.set("limit", None)
        return f"{a.sql(dialect='postgres', comments=False)} FETCH FIRST {self.sinir} ROWS WITH TIES"

    def sinirsiz_say(self) -> str:
        """LIMIT olmasaydı kaç satır dönerdi."""
        a = self.agac.copy()
        for ad in ("limit", "offset", "order"):
            a.set(ad, None)
        return f"SELECT COUNT(*) AS toplam FROM ({a.sql(dialect='postgres', comments=False)}) AS hepsi"


def denetle(sql: str) -> Temiz:
    if not isinstance(sql, str) or not sql.strip():
        raise SqlReddi("Sorgu boş")
    if len(sql) > EN_UZUN:
        raise SqlReddi("Sorgu çok uzun")
    if "\0" in sql:
        raise SqlReddi("Sorguda geçersiz karakter var")
    try:
        parcalar = [p for p in sqlglot.parse(sql, read="postgres") if p is not None and not isinstance(p, exp.Semicolon)]
    except (sqlglot.errors.SqlglotError, RecursionError) as h:
        raise SqlReddi("SQL okunamadı: " + re.sub("\x1b\\[[0-9;]*m", "", str(h))[:200]) from None
    if len(parcalar) != 1:
        raise SqlReddi("Tek komut olmalı, birden çok komut kabul edilmez")
    agac = parcalar[0]
    if not isinstance(agac, (exp.Select, exp.SetOperation)):
        raise SqlReddi("Yalnız SELECT çalıştırılır")

    ara = set()
    for w in agac.find_all(exp.With):
        if w.args.get("recursive"):
            raise SqlReddi("WITH RECURSIVE kabul edilmez")
        for c in w.expressions:
            if not isinstance(c.this, (exp.Select, exp.SetOperation)):
                raise SqlReddi("WITH içinde yalnız SELECT olabilir")
            ad = c.alias.lower()
            if ad in GORUNUMLER or ad.startswith("pg_"):
                raise SqlReddi(f"WITH içindeki ad kullanılamaz: {ad}")
            ara.add(ad)

    gorunumler = set()
    for d in agac.walk():
        if isinstance(d, YASAK):
            raise SqlReddi(f"Kabul edilmeyen deyim: {type(d).__name__.upper()}. Yalnız okuyan tek SELECT yaz")
        if isinstance(d, BUGUN):
            raise SqlReddi("Bugünün tarihi işlevle alınmaz. Bugün verinin ölçü günüdür, TARİH satırında yazıyor, onu DATE '...' olarak yaz")
        if isinstance(d, exp.Table):
            _tablo(d, ara, gorunumler)
        elif isinstance(d, exp.Func) and not isinstance(d, ISLEVLER):
            raise SqlReddi(f"Kabul edilmeyen işlev: {(d.name if isinstance(d, exp.Anonymous) else d.sql_name()).lower()}")
        elif isinstance(d, exp.Coalesce) and any(isinstance(x, exp.Literal) and x.name.strip() in ("0", "0.0") for x in d.expressions):
            raise SqlReddi("coalesce(..., 0) yazma: boş değer veri yok demektir, sıfır değildir")
        elif isinstance(d, exp.Cast) and str(d.to.this).split(".")[-1].upper() not in TURLER:
            raise SqlReddi(f"Kabul edilmeyen tür: {d.to.sql(dialect='postgres')}")
        elif isinstance(d, exp.Ordered) and d.args.get("desc"):
            d.set("nulls_first", False)             # PostgreSQL büyükten küçüğe sıralarken boşu başa koyar, "en yeni" boş çıkardı
    if not gorunumler:
        raise SqlReddi("Sorgu hiçbir hazir görünümünü okumuyor")
    return Temiz(agac, gorunumler)


def _tablo(t: exp.Table, ara: set[str], gorunumler: set[str]):
    if not isinstance(t.this, exp.Identifier):
        raise SqlReddi("FROM içinde işlev kullanılamaz")
    ad, sema = t.name.lower(), t.db.lower()
    if t.catalog or sema not in ("", "hazir"):
        raise SqlReddi(f"Bu şema okunamaz: {t.db or t.catalog}. Yalnız hazir görünümleri okunur")
    if not sema and ad in ara:
        return
    if ad not in GORUNUMLER:
        raise SqlReddi(f"Böyle bir görünüm yok: {t.name}. Olanlar: {', '.join(sorted(GORUNUMLER))}")
    gorunumler.add(ad)
    t.set("this", exp.to_identifier(ad))
    t.set("db", exp.to_identifier("hazir"))
