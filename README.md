# Blind Spot Map

[Türkçe](README.tr.md)

A map of five African countries (Kenya, Ethiopia, Somalia, Uganda, Nigeria) that puts two things side by side: how severe hunger is in an area, and how old the water point records for that area are. Where hunger is at crisis level and the records are old or missing, we call it a **blind spot**.

![The map: a panel with the counts on the left, five countries coloured by hunger and record age on the right](images/map-en.png)

In October 2026, hunger was at crisis level in 772 of 2,589 areas. WPdx, the shared water point database, has no record from the last three years for any of those 772, and no record at all for 488 of them (measured on 30 December 2026). Of those 488, 166 are in Somalia, for which WPdx holds no records at all.

First version, 31 December 2026. If you find a mistake, please [open an issue](../../issues/new/choose).

## What it does not show

- **It does not show thirst or drought.** It shows the age of the records. No record does not mean no water, and a fresh record does not mean water is flowing today.
- For water it looks only at WPdx. Data from some organisations is missing because permission was refused or is still pending.
- It does not say why people are hungry or how many they are, and it does not predict anything.
- It should not be used on its own to decide where aid goes.

More in Turkish: [limits](belgeler/6-sinirliliklar.txt), [known data problems](belgeler/3-veri-kusurlari.txt).

## Quick start

The finished site is in `docs/`. You need Python 3.12 or newer, but no packages, no data download and no keys:

```
git clone https://github.com/FlyerFukas/blind-spot-map.git
cd blind-spot-map
python -X utf8 kod/birlestir/uret.py --ac
```

On macOS and Linux you may have to type `python3`. Your browser opens the Turkish page, English is at http://localhost:8765/en/. Press Ctrl+C to stop. Opening the HTML file by double click does not work, and on Windows `python -m http.server` may serve the map library with the wrong type, so use the command above.

To rebuild the site from the raw data you also need the packages and about 0.5 GB of disk:

```
python -m pip install -r requirements.txt
python -X utf8 kod/indir/indir.py wpdx fews_aclik
python -X utf8 kod/birlestir/uret.py izinli
python -X utf8 kod/birlestir/uret.py --ac
```

The last command now opens your own build, English at http://localhost:8765/izinli/en/. If the build stops with `SAYILAR TUTMUYOR` ("the numbers do not match"), a source has changed since we measured. Once FEWS NET publishes an assessment newer than October 2026 this will happen to everyone. The check is there on purpose. To go on, change `BEKLENEN` in `kod/birlestir/kaynaklar.py` on your own copy, see [CONTRIBUTING.md](CONTRIBUTING.md#when-the-numbers-do-not-match).

This was written and run on Windows 11. A full rebuild on macOS or Linux has not been tried yet.

## Ask the data: the agent team

`ajanlar/` holds a small team of agents that answers questions about the database, in Turkish. It is built with [LangGraph](https://github.com/langchain-ai/langgraph) and runs on your own computer with [Ollama](https://ollama.com/). No question leaves your machine and no API key is needed.

A question passes through these steps:

1. **Router** decides whether the answer is in the data or in a document.
2. **Data checker** looks at every question. It says how old the data is, where there is none, and stops questions the data cannot answer.
3. **SQL agent** writes one read-only query. Code checks it before it runs, and the database user can only read.
4. **Document agent** searches guides and quotes the sentence it used. The guides are not in this repository, see below.
5. **Writer** and **critic**: one writes the answer, the other compares it with the evidence, at most twice.
6. **You** approve. Nothing goes to the output file unless you type `evet` (yes).

To set it up you need Python 3.11 or newer, Ollama, and the database above (`python -X utf8 kod/veritabani/kur.py`, [steps in Turkish](belgeler/4-kurulum.md)). In PowerShell:

```
cd ajanlar
python -m venv .venv-ajan
.venv-ajan\Scripts\python -m pip install -r requirements.txt -c requirements-kilit.txt
ollama pull qwen3.5:4b
.\sor.bat "Turkana'da en son su kaydı ne zaman?"
```

The model name is in `ajanlar/ayar.toml`. Without `kod/veritabani` built, data questions stop with a clear message.

**Document questions** are off until you add the texts yourself. `ajanlar/belge/izinler.txt` lists each guide with its link and licence and shows the file format. After adding them, run `ollama pull bge-m3` and `.venv-ajan\Scripts\python belge_dizini_kur.py`.

**It makes mistakes.** The model is small and can write a query that counts the wrong thing. Read the note and the source under each answer, and check a number before you use it.

**How good is it?** We test the team on a separate set of questions that is not published, so that nobody, including the agents, can tune to it. Its first run was on 31 December 2026, and **it failed: 10 of 40 correct.**

| Questions | Correct | Needed to pass |
|---|---|---|
| Answer is in the data | 4 of 20 | 17 |
| The data cannot answer | 4 of 10 | 9 |
| Deliberately broken data | 2 of 10 | 9 |

So treat the agent team as an experiment and do not rely on its answers. The map does not use it: its numbers are calculated and checked separately.

## What is where

Folder, file and function names are in Turkish. [CONTRIBUTING.md](CONTRIBUTING.md#turkish-names) has a small glossary.

| Folder | What is inside |
|---|---|
| `docs/` | The built site, ready to serve |
| `harita/` | Source of the site: template, styles, JavaScript, all text in Turkish and English |
| `kod/indir/` | Downloads the raw data and writes a small record (`.kunye.json`) next to each file |
| `kod/birlestir/` | Joins hunger areas with water points and builds the site |
| `kod/temizle/`, `kod/veritabani/` | Optional PostgreSQL/PostGIS database: cleaning rules, tables and views in SQL |
| `ayar/` | Settings: countries, sources, publishing |
| `ajanlar/` | Optional agent team that answers questions from the database, in Turkish |
| `sorular/` | The questions shown on the page, with answers and their limits |
| `veri/` | Download records only. The raw files are not in the repository |
| `belgeler/` | Documentation, in Turkish |
| `test/` | Tests |

## Status

| Part | State |
|---|---|
| Map in Turkish and English, table and GeoJSON to download | Working |
| Downloaders with checks | Working, except climate: those tables are copied from a separate project that is not published here |
| PostgreSQL/PostGIS database | Can be built from the open sources with Docker, tried on Windows only. Drought, water price and the sources we have no permission for stay empty. [Steps, in Turkish](belgeler/4-kurulum.md) |
| Question-answering agents (LangGraph, local models with Ollama) | Experimental: runs, but got 10 of 40 test questions right. In Turkish, tried on Windows only. [How it works](#ask-the-data-the-agent-team) |
| Automatic monthly update | Not started |

What comes next is in [ROADMAP.md](ROADMAP.md).

## Contributing

Corrections, translations, code and new ideas are all welcome, and you are free to build your own version on top of this. Start with [CONTRIBUTING.md](CONTRIBUTING.md). If you know one of these places and the map looks wrong, a [data error report](../../issues/new/choose) helps a lot.

## Sources and licences

- **Code:** [MIT](LICENSE).
- **Our own documents and map text:** [CC BY-NC 4.0](LICENSE-CONTENT.md). Credit us, no commercial use.
- **Data** is covered by neither of these. Each source keeps its own terms:
  - Hunger phases and area boundaries: [FEWS NET](https://fews.net/).
  - Water points: [WPdx](https://www.waterpointdata.org/). We treat it as CC BY-SA 4.0, so share anything derived from it under the same licence.
  - [IPC](https://www.ipcinfo.org/) analyses, only in the optional database, not on the page: non-commercial use only, [CC BY-NC-SA 3.0 IGO](https://creativecommons.org/licenses/by-nc-sa/3.0/igo/).
  - Food prices: FEWS NET and WFP. District boundaries: OCHA and [geoBoundaries](https://www.geoboundaries.org/). Water points in Nigeria, in one question: GRID3.
  - Drought: contains modified Copernicus information. Neither the European Commission nor ECMWF is responsible for this use.

Full list, in Turkish: [KAYNAKLAR.md](KAYNAKLAR.md). None of these organisations has endorsed or supported this project.
