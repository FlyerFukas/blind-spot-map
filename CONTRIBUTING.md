# Contributing

Thanks for looking. You do not have to be a programmer: reporting a wrong record or a clumsy sentence is a real contribution. You can write issues and pull requests in English or Turkish.

## Set up

You need Python 3.12 or newer (developed on 3.14). Node.js is optional and used by one test. No API keys or passwords are needed.

```
git clone https://github.com/FlyerFukas/blind-spot-map.git
cd blind-spot-map
python -m venv .venv
```

Activate it (`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on macOS and Linux), then:

```
python -m pip install -r requirements.txt
```

## Run the tests

```
python -X utf8 -m pytest test -q
```

These run without the raw data. `test_indir.py` checks the downloaders with fake responses and never goes online. `test_yayin.py` checks the built site, using `docs/` if you have not built your own. `test_veritabani.py` checks the optional database and is skipped if you have not built it. Tests that need the raw data are skipped too, which is fine.

The same command runs on every pull request, but that automatic check **does not build the site**. It only looks at the `docs/` already in the repository. After changing `harita/`, `kod/birlestir/` or a country, build the site yourself and run the tests again.

The agent team in `ajanlar/` has its own packages and tests:

```
cd ajanlar
python -m venv .venv-ajan
.venv-ajan\Scripts\python -m pip install -r requirements.txt -c requirements-kilit.txt
.venv-ajan\Scripts\python -m pytest
```

They need no model. Tests that read the database are skipped if you have not built it, and the document tests are skipped because the texts are not in the repository. Two of the files use Windows commands, so expect failures there on macOS and Linux.

## Change the site

Edit the files in `harita/`, never the ones in `docs/`. To see your change, download the two sources once and build:

```
python -X utf8 kod/indir/indir.py wpdx fews_aclik
python -X utf8 kod/birlestir/uret.py izinli
python -X utf8 kod/birlestir/uret.py --ac
```

Your build goes to `yayin/izinli/`, which git ignores. Please leave `docs/` out of your pull request, the maintainer rebuilds it after merging.

### When the numbers do not match

The build compares its counts with the ones measured on 30 December 2026 and stops with `SAYILAR TUTMUYOR` if they differ. The downloader always takes the newest FEWS NET assessment, so once a newer one is out this will happen to everyone, without any mistake of yours. If you only want to see a text or style change, you can update `BEKLENEN` in `kod/birlestir/kaynaklar.py` locally. Do not include that in a pull request unless you can explain what changed in the source.

## Fix a translation or a sentence

All page text is in `harita/metin.toml`, Turkish (`tr`) and English (`en`) side by side. Words in `{braces}` are filled in by the code, keep them. `izinli_tr` and `izinli_en`, where present, are the ones shown on the published page.

The questions are different: the Turkish original is in `sorular/sorular.json`, the English in `harita/sorular_en.toml`. Numbers there are placeholders (`{1}`, `{2}`) taken from the Turkish text. If you change the Turkish, the build stops and tells you which `iz` value to write after you have checked the English.

Please do not use long dashes, a test checks for them.

## Report a data error

Use the "Data error" issue form. Give the area code or the link you get after clicking an area (the part after `#`), what the map says, and how you know it is different.

We do not correct source records by hand. If WPdx or FEWS NET has it wrong, the fix belongs there, and we can note it in `belgeler/3-veri-kusurlari.txt`. If we read the source wrongly, that is our bug.

Do not post names, phone numbers or other personal details of people at a water point.

## Add a country

Only countries with FEWS NET hunger data can work. Please open an issue first, because some page text says "five countries".

1. Add a block to `ayar/ulkeler.toml` (name, HDX name, two-letter code).
2. Add the country to `ULKELER` in `kod/birlestir/kaynaklar.py`, and its name in both languages under `[ulke]` in `harita/metin.toml`.
3. Download: `python -X utf8 kod/indir/indir.py wpdx fews_aclik XXX` with the three-letter code.
4. Build. It stops because the totals changed. Check the new counts, then update `BEKLENEN`.
5. Put the country name on the map: add `M.ulke.XXX` with a longitude and latitude to the label list in `harita/harita.js` (search for `M.ulke.NGA`).
6. Add its English name to `ic` in `kod/birlestir/sinir.py`, so the background map treats it as one of ours.
7. Update the fixed counts in `test/test_yayin.py` (2589 areas, 772 in crisis), then run the tests on your own build.
8. Check that the country fits the map view (`HEPSI` in `harita/harita.js`) and the sharing image (`kod/birlestir/paylasim.py`), and look for "five" and "beş" in `harita/metin.toml`.

## Add a water source

**Permission comes first.** If a licence sets conditions, or two pages state different ones, we publish only if we can meet the stricter one. If the owner refused, or has not answered yet, we do not publish, and we do not keep a downloader for it here either. Open an issue with the link to the licence before you write code. Until that is settled, do not put its data, counts or summaries in an issue, a pull request or a commit.

After that:

1. Describe the source in `ayar/kaynaklar.toml` and write its downloader in `kod/indir/kaynaklar.py` (add it to `TUM`). Do not save columns with personal information.
2. Tell the map where the files are (`SU` in `kod/birlestir/kaynaklar.py`) and how to read place and date (`SUTUN` and `noktalar` in `kod/birlestir/karne.py`).
3. Add its name and description under `[su.<name>]` in `harita/metin.toml`, and its name to `izinli` in `ayar/yayin.toml`.
4. The published text says that only WPdx is used, so those sentences need to change too. We can do this part together.
5. Add the owner and licence to `KAYNAKLAR.md`.

What counts is the date someone looked at the water point, not the date a file was uploaded. If a source only has the second, say so.

## Work on the agent team

- Settings (model, limits, database name) are in `ajanlar/ayar.toml`. The graph is in `ajanlar/ekip/akis.py`, one file per agent next to it.
- To try another model, pull it with Ollama and change `ad` under `[model]`. Say in the pull request which questions you tried and what changed.
- Every file access goes through `ajanlar/ekip/kapi.py`, and every query through `ajanlar/ekip/sqlkapi.py`. Please do not open a way around them, the tests look for that.
- Rules in the code must be general. Do not write a rule for one question, place or number.
- Do not commit document texts, `ajanlar/belge/dizin.json`, or your own questions and answers. Git already ignores them.

## Branches and pull requests

1. Fork the repository and make a branch from `main` with a short name, for example `fix-uganda-text`.
2. Keep one topic per pull request.
3. Run the tests.
4. Open the pull request and say what changed and how you checked it. For visible changes add a screenshot.

For anything large, open an issue first so you do not spend time on something that will not fit.

By contributing you agree that your code is shared under [MIT](LICENSE) and your text under [CC BY-NC 4.0](LICENSE-CONTENT.md).

## Turkish names

The project started in Turkish and names in the code stayed that way. New code can follow the names around it. Plain English is fine in comments.

| Turkish | English |
|---|---|
| `harita` | map |
| `kod` | code |
| `ajanlar`, `ekip` | agents, team |
| `ayar` | settings |
| `veri`, `ham`, `temiz` | data, raw, clean |
| `belgeler` | documents |
| `sorular` | questions |
| `kaynak`, `kaynaklar` | source, sources |
| `indir` | download |
| `birlestir` | combine |
| `uret` | build |
| `yayin`, `izinli` | publication, "permitted" (the version we may publish) |
| `ulke`, `il`, `ilce`, `bolge` | country, province, district, area |
| `aclik`, `duzey`, `kriz` | hunger, phase, crisis |
| `su`, `kuyu`, `nokta` | water, well, point |
| `kayit` | record |
| `taze`, `eski`, `cok_eski`, `yok`, `tarihsiz` | fresh, old, very old, none, undated |
| `hal` | status |
| `karne` | report card (what you see after clicking an area) |
| `kunye` | download record: address, time, checksum, licence |
| `sinir` | boundary, or limit |
| `beklenen` | expected |
| `metin`, `sayfa`, `paylasim` | text, page, sharing image |
