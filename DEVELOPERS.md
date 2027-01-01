# Developer guide

For people who want to use the data, change the site or build something on top of it. You do not need to know Turkish. Folder, file and function names are in Turkish, so there is a [glossary](#turkish-names) at the end.

Rules for pull requests are in [CONTRIBUTING.md](CONTRIBUTING.md).

- [Where things are](#where-things-are)
- [With and without the raw data](#with-and-without-the-raw-data)
- [Which file makes which](#which-file-makes-which)
- Recipes: [use the data](#use-the-data-in-your-own-project), [text](#change-the-text), [language](#add-a-language), [colours and layout](#change-colours-and-layout), [freshness limit](#change-the-freshness-limit), [country](#add-a-country), [water source](#add-a-water-source)
- [Turkish names](#turkish-names)

## Where things are

| You want to change | Look in |
|---|---|
| Text on the page, both languages | `harita/metin.toml` |
| Page structure | `harita/index.html` |
| Colours, type, spacing | `harita/stil.css` |
| Chart, map, search, area card | `harita/harita.js` |
| How records are counted as fresh or old in the browser | `harita/hesap.js` |
| Which water points fall in which area | `kod/birlestir/karne.py` |
| Paths, measuring day, limits, expected counts | `kod/birlestir/kaynaklar.py` |
| The CSV and GeoJSON people download | `kod/birlestir/indirme.py` |
| Downloaders | `kod/indir/kaynaklar.py`, addresses in `ayar/kaynaklar.toml` |
| Countries | `ayar/ulkeler.toml` |
| Water sources and freshness buttons on the page | `ayar/yayin.toml` |

The folders at the top level:

| Folder | What is inside |
|---|---|
| `docs/` | The built site, ready to serve |
| `examples/` | A notebook that loads the data and draws two charts |
| `harita/` | Source of the site: template, styles, JavaScript, all text in Turkish and English |
| `kod/indir/` | Downloads the raw data and writes a small record (`.kunye.json`) next to each file |
| `kod/birlestir/` | Joins hunger areas with water points and population, and builds the site |
| `kod/temizle/`, `kod/veritabani/` | Optional PostgreSQL/PostGIS database: cleaning rules, tables and views in SQL |
| `ayar/` | Settings: countries, sources, publishing |
| `ajanlar/` | Optional agent team that answers questions from the database, in Turkish |
| `sorular/` | The questions shown on the page, with answers and their limits |
| `veri/` | Download records only. The raw files are not in the repository |
| `belgeler/` | Documentation, in Turkish |
| `test/` | Tests |

Nothing in `docs/` is edited by hand.

## With and without the raw data

**Without downloading anything** you can use the published data, run the finished site, try out changes to the styles and the JavaScript, and run the tests that do not need raw data.

**You need the raw data** to rebuild the site: after changing text, page structure, settings, countries, sources or the Python code.

Measured on one Windows 11 computer on 1 January 2027, so expect yours to differ:

| Step | Time | Disk |
|---|---|---|
| Install the Python packages | 3.5 minutes | 463 MB |
| Download the three sources | 5.5 minutes | 670 MB |
| Add up the population, first build only | a few minutes per country, not timed for all five. Needs the internet | under 1 MB |
| Build the site | about a minute | 6.5 MB |

To set this up once, after the [set up steps](CONTRIBUTING.md#set-up):

```
python -X utf8 kod/indir/indir.py wpdx fews_aclik ghs_pop
```

Then, after every change:

```
python -X utf8 kod/birlestir/uret.py izinli
python -X utf8 kod/birlestir/uret.py --ac
```

The first command builds into `yayin/izinli/`, the second opens it. English is at http://localhost:8765/izinli/en/. A full rebuild has been tried on Windows 11 only, not on macOS or Linux. If the build stops with `SAYILAR TUTMUYOR` ("the numbers do not match"), see [When the numbers do not match](CONTRIBUTING.md#when-the-numbers-do-not-match).

## Which file makes which

```mermaid
flowchart TD
    I["kod/indir/indir.py"] --> H["veri/**/ham/<br/>raw files"]
    H --> N["kod/temizle/nufus.py"]
    N --> T["veri/acik/temiz/nufus/<br/>people per area"]
    H --> U["kod/birlestir/uret.py"]
    T --> U
    S["harita/<br/>text, styles, JavaScript"] --> U
    Y["ayar/<br/>settings"] --> U
    U --> Z["yayin/izinli/<br/>the site"]
    Z -. copied by the maintainer .-> D["docs/<br/>the published site"]
```

The map is a static site and needs no server or database. `uret.py` runs the population step itself if its tables are missing. Inside the built site:

| File | Made by | What it holds |
|---|---|---|
| `index.html`, `en/index.html` | `sayfa.py` | The page in Turkish and English, with its text inside |
| `veri/karneler.json` | `uret.py` | One record per area, used by the chart and the card |
| `veri/bolgeler.json` | `uret.py` | Simplified area shapes |
| `veri/ozet.json` | `uret.py` | Measuring day, freshness limits, population totals |
| `indir/blind-spot-regions.csv`, `.geojson` | `indirme.py` | The files people download |
| `harita.js`, `hesap.js`, `stil.css` | copied from `harita/` | Unchanged |

One record in `karneler.json`, with the names translated:

```
"UG2026C3038605": {                     area code from FEWS NET
  "ulke": "UGA",                        country
  "ad": "Moroto",                       name
  "ust": "Northern",                    larger area it belongs to
  "kusak": "Central Karamoja ...",      livelihood zone
  "nufus": 84939,                       population
  "aclik": {                            hunger
    "duzey": 3,                         phase, 1 to 5
    "baslangic": "2026-10-01",          from
    "bitis": "2026-10-31",              to
    "yardim_dahil": false },            takes food aid into account
  "su": { "wpdx": {                     water, by source
    "kayit": 339,                       number of records
    "en_yeni": "2014-07-16",            date of the latest record
    "kurum": 3 } } }                    number of reporting organisations
```

These names can change with the site. For your own project use the CSV or GeoJSON, whose columns are in English.

## Use the data in your own project

- CSV: https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.csv
- GeoJSON with area boundaries, 2.9 MB: https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.geojson

The quickest way in is the notebook [`examples/first-look.ipynb`](examples/first-look.ipynb), which you can also [open in Colab](https://colab.research.google.com/github/FlyerFukas/blind-spot-map/blob/main/examples/first-look.ipynb).

Both files can be loaded straight from a web page on another domain. In Python:

```python
import pandas as pd

url = "https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.csv"
areas = pd.read_csv(url)
crisis = areas[areas.hunger_phase >= 3]
print(crisis.groupby("country").wpdx_status_3y.value_counts())
```

In JavaScript:

```js
const url = 'https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.geojson'
const areas = await (await fetch(url)).json()
const crisis = areas.features.filter(a => a.properties.hunger_phase >= 3)
```

| Column | Meaning |
|---|---|
| `area_id` | FEWS NET area code. Add it after `#` in the map's address to open that area |
| `country_code`, `country` | Three-letter code and name |
| `area_name`, `admin_areas` | Name, and the larger areas it belongs to |
| `livelihood_zone` | Empty for Ethiopia, the source does not give it |
| `hunger_phase` | 1 to 5. 3 is crisis, 4 is emergency |
| `hunger_from`, `hunger_to` | Days the phase applies to |
| `phase_includes_aid` | `true` if the phase takes food aid into account |
| `wpdx_records` | Number of records. 0 means none was found, not that there is no water |
| `wpdx_latest_record` | Date of the latest one, empty if there is none |
| `wpdx_organisations` | Number of reporting organisations |
| `wpdx_status_3y` | `fresh`, `old` (3 to 5 years), `very_old`, `no_record` or `undated` |
| `population_estimate`, `population_year` | People living there, an estimate. Not the number of hungry people |
| `population_unreliable` | `true` if the area is smaller than 25 square kilometres |
| `drought_spei12`, `drought_month` | Drought value of 12 months (negative is dry, -1.5 and below is severe) and the month they end in. Empty for Nigeria. Does not measure crop loss |
| `data_date` | The age of each record is counted back from this day |
| `source` | Credit line |

Please credit the sources and share the WPdx columns under the same licence, see [Sources and licences](README.md#sources-and-licences). The boundaries are simplified and not suitable for measuring.

## Change the text

1. Find the sentence in `harita/metin.toml` and edit `en`, and `tr` if you can. Words in `{braces}` are filled in by the code, keep them. If `izinli_en` or `izinli_tr` is there, that is the one shown on the page.
2. Build and open, [as above](#with-and-without-the-raw-data).

The questions on the page are separate: Turkish in `sorular/sorular.json`, English in `harita/sorular_en.toml`. Numbers there are placeholders (`{1}`, `{2}`) taken from the Turkish text. If you change the Turkish, the build stops and tells you which `iz` value to write after you have checked the English.

## Add a language

Nobody has tried this, and it is more than translating: the code knows only Turkish and English. Please open an issue first. These places need work:

- `harita/metin.toml` and `harita/sorular_en.toml`: a translation next to every `en`.
- `kod/birlestir/sayfa.py`: `DILLER` (languages), `AYLAR` (month names), and every place that chooses with `dil == "en"`. The page has one link to "the other language", three languages need a list.
- `harita/harita.js` and `harita/hesap.js`: every `dil === 'tr'`, mostly number formats.
- `kod/birlestir/indirme.py`: the README that comes with the downloads.

## Change colours and layout

Colours are at the top of `harita/stil.css`, under `:root`:

| Name | Used for |
|---|---|
| `--mavi` | fresh record |
| `--eski`, `--cok-eski` | old and very old record |
| `--yok` | outline of "no record" |
| `--alti`, `--kriz`, `--acil` | area colour: below crisis, crisis, emergency |
| `--kagit`, `--zemin`, `--murekkep`, `--soluk`, `--cizgi` | paper, background, ink, muted text, lines |

To see a change in the styles or the JavaScript without the raw data, edit the file in `harita/`, copy it over the one in `docs/` and open the site:

```
cp harita/stil.css docs/stil.css
python -X utf8 kod/birlestir/uret.py --ac
```

This works as long as you have not built your own version: once `yayin/` exists, that is what opens. Before you commit, put `docs/` back with `git restore docs`.

The images shown when the link is shared (`harita/paylasim-en.png`, `-tr.png`) are not remade by the build.

## Change the freshness limit

**The buttons on the page** (1, 2, 3 and 5 years) are `tazelik` in `ayar/yayin.toml`. Add or remove a number and build. One test in `test/test_yayin.py` expects exactly these four and has to be updated too.

**The default** is `TAZE_YIL, ESKI_YIL = 3, 5` in `kod/birlestir/kaynaklar.py`: fresh up to 3 years, old up to 5, very old after that. The default has to be one of the buttons. Build once. It stops and prints the new counts after `çıkan`. Put them in `BEKLENEN` in the same file and build again. With 4 and 6, for example, 20 of the 772 areas in crisis have a fresh record instead of 0.

The column `wpdx_status_3y` has the three years in its name and its description. If you change the default, rename it.

## Add a country

Only countries with FEWS NET hunger data can work. Please open an issue first, because some page text says "five countries".

1. Add a block to `ayar/ulkeler.toml`, for example:
   ```toml
   [SSD]
   ad = "Güney Sudan"
   hdx = "south-sudan"
   iso2 = "SS"
   ```
2. Add it to `ULKELER` in `kod/birlestir/kaynaklar.py`.
3. Add its name in both languages under `[ulke]` in `harita/metin.toml`.
4. Put the name on the map: add the code with a longitude and latitude to `ETIKET` in `harita/harita.js`.
5. Download with the country code: `python -X utf8 kod/indir/indir.py wpdx fews_aclik SSD`. The population grid covers the whole world, so `ghs_pop` does not have to be downloaded again.
6. Make a drought table for the country, or the build stops with `FileNotFoundError`. We have no drought values for other countries, so this writes an empty one (change `SSD` in both places):
   ```
   python -X utf8 -c "import sys, csv; sys.path.insert(0, 'kod/birlestir'); import karne; csv.writer(open('veri/acik/temiz/kuraklik/kuraklik_SSD.csv', 'w', newline='')).writerows([['fnid', 'spei12', 'ay', 'ortusme']] + [[n, '', '', ''] for n in karne.bolgeler('SSD').fnid])"
   ```
7. Build. The first time takes a few minutes longer, because the population is added up. It stops because the totals changed. Check the new counts, put them in `BEKLENEN` and build again.
8. Look at the map and at the words "five" and "beş" in `harita/metin.toml`. Update the fixed counts in `test/test_yayin.py` (2589 areas, 772 in crisis) and run the tests.

We tried steps 1 to 7 with South Sudan on 1 January 2027: the download took about 2 minutes, and the totals became 2,669 areas and 844 in crisis. The site was built with those numbers. How the finished map looks with a sixth country has not been checked.

If WPdx has no records for the country, leave it out of `wpdx` in `SU` in `kaynaklar.py`, as is done for Somalia.

## Add a water source

Read the [rule about permission](CONTRIBUTING.md#add-a-country-or-a-water-source) first.

1. Describe the source in `ayar/kaynaklar.toml` and write its downloader in `kod/indir/kaynaklar.py` (add it to `TUM`). Do not save columns with personal information.
2. In `kod/birlestir/kaynaklar.py`, add the files to `SU`, one per country.
3. In `kod/birlestir/karne.py`, add its columns to `SUTUN` and a branch to `noktalar` that gives longitude, latitude, date and organisation.
4. Add `[su.<name>]` with `url`, `ad` (name) and `ne` (description) to `harita/metin.toml`, and the name to `izinli` in `ayar/yayin.toml`.
5. Add the owner and licence to `KAYNAKLAR.md`, and build.

We tried steps 2 to 4 with a made-up source. It showed up in the area card, and **only there**: the headline, the chart, the map and the CSV still count WPdx alone, and the page text says so. Three tests in `test/test_yayin.py` also expect WPdx to be the only source. Making a new source count everywhere is a larger change, so let us talk about it in an issue.

What counts is the date someone looked at the water point, not the date a file was uploaded. If a source only has the second, say so.

## The database and the agents

Both are optional and the map does not use them. To set up the database: `python -X utf8 kod/veritabani/kur.py`, [steps in Turkish](belgeler/4-kurulum.md). The tables are described in `kod/veritabani/SEMA.txt`, also in Turkish. For the agents see [ajanlar/README.md](ajanlar/README.md) and [CONTRIBUTING.md](CONTRIBUTING.md#work-on-the-agent-team).

## Turkish names

New code can follow the names around it. Plain English is fine in comments.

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
| `ad`, `ust`, `kusak` | name, parent area, livelihood zone |
| `nufus`, `guvensiz` | population, unreliable |
| `en_yeni`, `kurum` | latest, organisation |
| `gun`, `yil`, `olcu_gunu` | day, year, measuring day |
| `baslangic`, `bitis` | start, end |
| `dil`, `DILLER` | language, languages |
| `sutun`, `tablo`, `dosya` | column, table, file |
| `denetle`, `temizle`, `yukle`, `kur` | check, clean, load, set up |
| `ozet` | summary |
