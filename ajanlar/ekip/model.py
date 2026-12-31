"""Yerel model. Her çağrı bir biçimle yapılır, dönen yazı o biçime uymazsa bir kez daha sorulur."""
import time
from typing import TypeVar

import httpx
import ollama
from pydantic import BaseModel, ValidationError

from .olcum import Olcum, SinirAsildi

B = TypeVar("B", bound=BaseModel)


class ModelKapali(RuntimeError):
    """Model şu an çalıştırılamaz (Ollama kapalı ya da hata veriyor)."""


class BicimHatasi(ValueError):
    """Model iki denemede de istenen biçimde yazamadı."""


class Model:
    """Ortak kısım. Alt sınıf yalnız _cagir yazar: (metin, giriş token, çıkış token) döner."""

    def __init__(self, olcum: Olcum):
        self.olcum = olcum

    def _cagir(self, mesajlar: list[dict], sema: dict, sure: float) -> tuple[str, int, int]:
        raise NotImplementedError

    def sor(self, is_adi: str, talimat: str, girdi: str, bicim: type[B]) -> B:
        mesajlar = [{"role": "system", "content": talimat}, {"role": "user", "content": girdi}]
        for _ in range(2):
            t = time.monotonic()
            metin, giris, cikis = self._cagir(mesajlar, bicim.model_json_schema(), self.olcum.kalan())
            self.olcum.model(is_adi, giris, cikis, time.monotonic() - t)
            self.olcum.kalan()
            try:
                return bicim.model_validate_json(metin)
            except ValidationError:
                continue
        raise BicimHatasi(f"{is_adi}: model istenen biçimde yazamadı")


class YerelModel(Model):
    def __init__(self, olcum: Olcum, ayar: dict):
        super().__init__(olcum)
        self.a = ayar

    def _cagir(self, mesajlar, sema, sure):
        try:
            c = ollama.Client(host=self.a["adres"], timeout=sure).chat(
                model=self.a["ad"], messages=mesajlar, format=sema, think=False, keep_alive=self.a["bellekte_kal"],
                options={"temperature": self.a["sicaklik"], "num_ctx": self.a["baglam"], "num_predict": self.a["en_cok_cikti"]})
        except httpx.TimeoutException:
            raise SinirAsildi("Süre sınırı doldu, model cevap veremedi") from None
        except (ConnectionError, httpx.ConnectError):
            raise ModelKapali(f"Ollama açık değil ({self.a['adres']}). Ollama'yı başlatıp yeniden sor.") from None
        except ollama.ResponseError as h:
            raise ModelKapali(f"Ollama hata verdi: {h.error}") from None
        return c.message.content or "", c.prompt_eval_count or 0, c.eval_count or 0
