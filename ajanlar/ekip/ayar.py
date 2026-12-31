"""ayar.toml'u okur. Üst sınırı kodda duran ayarlar orada büyütülse de geçmez."""
import tomllib
from functools import cache

from . import kapi

EN_COK = {"elestirmen_tur": 2, "sql_tur": 5}


@cache
def ayar() -> dict:
    a = tomllib.loads(kapi.oku("ajanlar/ayar.toml"))
    for ad, ust in EN_COK.items():
        a["sinir"][ad] = min(int(a["sinir"][ad]), ust)
    return a


@cache
def iso2() -> dict[str, str]:
    """FEWS NET'in iki harfli kodu ve ülke adı. Bölge numarası bu kodla başlar."""
    return {b["iso2"]: b["ad"] for b in tomllib.loads(kapi.oku("ayar/ulkeler.toml")).values() if isinstance(b, dict) and "iso2" in b}


@cache
def ulkeler() -> dict[str, str]:
    """Kod ve ad. Yeni ülke yalnız ayar/ulkeler.toml'a eklenir."""
    return {kod: b["ad"] for kod, b in tomllib.loads(kapi.oku("ayar/ulkeler.toml")).items() if isinstance(b, dict) and "ad" in b}
