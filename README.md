<!-- Cover. Wide, about 1600x800 -->
[![Blind Spot Map: each dot is an area where hunger is at crisis level, placed at the year of its latest water point record. The last three years are empty](images/map-en.png)](https://flyerfukas.github.io/blind-spot-map/en/)

# Blind Spot Map

A map of where hunger is at crisis level but the shared water point records are old or missing, in Kenya, Ethiopia, Somalia, Uganda and Nigeria.

### [Open the live map](https://flyerfukas.github.io/blind-spot-map/en/)

[![Tests](https://github.com/FlyerFukas/blind-spot-map/actions/workflows/tests.yml/badge.svg)](https://github.com/FlyerFukas/blind-spot-map/actions/workflows/tests.yml) [![Code licence: MIT](https://img.shields.io/badge/code-MIT-blue)](LICENSE) [![Live map](https://img.shields.io/badge/map-live-b5401f)](https://flyerfukas.github.io/blind-spot-map/en/)

[Türkçe](README.tr.md)

| 2,589 | 772 | 0 |
|:---:|:---:|:---:|
| areas in five countries | of them with hunger at crisis level | of those 772 with a WPdx record from the last 3 years |

About 61 million people live in those 772 areas. That is everyone who lives there, not the number of people who are hungry.

Hunger: FEWS NET, October 2026. Water points: WPdx, measured on 30 December 2026. Population: GHS-POP, 2025 estimate.

<p align="center">
  <img src="images/area-card-en.png" width="70%" alt="An area opened on the map: its card shows the hunger phase, how many people live there and the water point records found in WPdx">
  <img src="images/phone-en.png" width="22%" alt="The same map on a phone">
</p>

## What it shows

The map puts two things side by side for each area: how severe hunger is, and how old the water point records are. It also gives an estimate of how many people live there. Where hunger is at crisis level and the records are old or missing, we call it a **blind spot**.

WPdx is the shared, open database of water points. It has no record from the last three years for any of the 772 areas in crisis, and no record at all for 488 of them. Of those 488, 166 are in Somalia, for which WPdx holds no records at all.

Click an area to open its card, or download everything as a [table](docs/indir/blind-spot-regions.csv) or [GeoJSON](docs/indir/blind-spot-regions.geojson). If you find a mistake, please [open an issue](../../issues/new/choose).

## What it does not show

- **It does not show thirst or drought.** It shows the age of the records. No record does not mean no water, and a fresh record does not mean water is flowing today.
- For water it looks only at WPdx. Data from some organisations is missing because permission was refused or is still pending.
- It does not say why people are hungry or how many they are, and it does not predict anything.
- The population is an estimate, not a count. It is not reliable in areas smaller than 25 square kilometres, mostly towns.
- It should not be used on its own to decide where aid goes.

More in Turkish: [limits](belgeler/6-sinirliliklar.txt), [known data problems](belgeler/3-veri-kusurlari.txt).

## How it works

[BUILT_WITH.md](BUILT_WITH.md) lists the tools and methods behind the map and the agents, and where each one is in the code.

### From the sources to the map

```mermaid
flowchart TD
    F["FEWS NET<br/>hunger phases, area boundaries"] --> D
    W["WPdx<br/>water points"] --> D
    G["GHS-POP<br/>population grid"] --> D
    D["Download and check<br/>a record is kept for every file"]
    D --> J["Join<br/>water points and people per area"]
    J --> C{"Do the counts match<br/>the measured ones?"}
    C -- yes --> M["Map, table, GeoJSON"]
    C -- no --> S["Build stops"]
    D -. optional .-> T["Clean, with prices and IPC added<br/>rules and tests in SQL"]
    T -.-> P[("PostgreSQL + PostGIS")]
    P -.-> A["Agent team<br/>experimental"]
```

The map is a static site and needs no server or database. The dotted path is separate: a PostGIS database you can build on your own computer to query the data with SQL, and the agent team that reads from it.

### The agent team (experimental, 10 of 40)

`ajanlar/` holds a small team of agents that answers questions about the database, in Turkish. **It failed its first test: 10 of 40 answers were correct.** Treat it as an experiment. The map does not use it.

```mermaid
flowchart TD
    Q["Your question"] --> R["Router<br/>data or document?"]
    R --> V["Data checker<br/>how old, where is it missing?"]
    V -- data --> S["SQL agent<br/>one read-only query, checked by code"]
    V -- document --> B["Document agent<br/>quotes the sentence it used"]
    V -- "data cannot answer" --> N["Says so"]
    S --> Y["Writer"]
    B --> Y
    N --> Y
    Y --> E["Critic<br/>compares the answer with the evidence"]
    E -- "fix it, at most twice" --> Y
    E --> H{"You approve?"}
    H -- "evet (yes)" --> O["Saved to the output file"]
    H -- no --> X["Not saved"]
```

It is built with [LangGraph](https://github.com/langchain-ai/langgraph) and runs on your own computer with [Ollama](https://ollama.com/). No question leaves your machine and no API key is needed. [Set it up](#try-the-agent-team).

## Build on it

- **Use the data.** One [CSV](https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.csv) or [GeoJSON](https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.geojson) with English columns, nothing to install. [Columns and examples](DEVELOPERS.md#use-the-data-in-your-own-project)
- **Change the site.** Text, colours and the freshness limit each have a short recipe. Styles can be tried without downloading the raw data. [Recipes](DEVELOPERS.md#change-the-text)
- **Add a country.** It works for countries with FEWS NET hunger data. [Steps](DEVELOPERS.md#add-a-country)

The code has Turkish names. [DEVELOPERS.md](DEVELOPERS.md) explains them in English and shows which file does what. To send something back, read [CONTRIBUTING.md](CONTRIBUTING.md) or pick a [good first issue](../../issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).

## Quick start

The finished site is in `docs/`. You need Python 3.12 or newer, but no packages, no data download and no keys:

```
git clone https://github.com/FlyerFukas/blind-spot-map.git
cd blind-spot-map
python -X utf8 kod/birlestir/uret.py --ac
```

On macOS and Linux you may have to type `python3`. Your browser opens the Turkish page, English is at http://localhost:8765/en/. Press Ctrl+C to stop. Opening the HTML file by double click does not work, the page has to come from a server.

<details>
<summary><b>Rebuild the site from the raw data</b></summary>

You also need the packages and about 1.2 GB of disk:

```
python -m pip install -r requirements.txt
python -X utf8 kod/indir/indir.py wpdx fews_aclik ghs_pop
python -X utf8 kod/birlestir/uret.py izinli
python -X utf8 kod/birlestir/uret.py --ac
```

The first build also adds up the population of every area. That can take a few minutes per country and needs the internet.

The last command now opens your own build, English at http://localhost:8765/izinli/en/. If the build stops with `SAYILAR TUTMUYOR` ("the numbers do not match"), a source has changed since we measured. Once FEWS NET publishes an assessment newer than October 2026 this will happen to everyone. The check is there on purpose. To go on, change `BEKLENEN` in `kod/birlestir/kaynaklar.py` on your own copy, see [CONTRIBUTING.md](CONTRIBUTING.md#when-the-numbers-do-not-match).

This was written and run on Windows 11. A full rebuild on macOS or Linux has not been tried yet.

</details>

## Try the agent team

We test it on a separate set of questions that is not published, so that nobody, including the agents, can tune to it. First run, 31 December 2026:

| Questions | Correct | Needed to pass |
|---|---|---|
| Answer is in the data | 4 of 20 | 17 |
| The data cannot answer | 4 of 10 | 9 |
| Deliberately broken data | 2 of 10 | 9 |

The model is small and can write a query that counts the wrong thing. Read the note and the source under each answer, and check a number before you use it.

<details>
<summary><b>Set it up</b></summary>

You need Python 3.11 or newer, Ollama, and the database (`python -X utf8 kod/veritabani/kur.py`, [steps in Turkish](belgeler/4-kurulum.md)). In PowerShell:

```
cd ajanlar
python -m venv .venv-ajan
.venv-ajan\Scripts\python -m pip install -r requirements.txt -c requirements-kilit.txt
ollama pull qwen3.5:4b
.\sor.bat "Turkana'da en son su kaydı ne zaman?"
```

The model name is in `ajanlar/ayar.toml`. Without the database, data questions stop with a clear message.

**Document questions** are off until you add the texts yourself. `ajanlar/belge/izinler.txt` lists each guide with its link and licence and shows the file format. After adding them, run `ollama pull bge-m3` and `.venv-ajan\Scripts\python belge_dizini_kur.py`.

</details>

## What is where

Folder, file and function names are in Turkish. [DEVELOPERS.md](DEVELOPERS.md#turkish-names) has a small glossary.

| Folder | What is inside |
|---|---|
| `docs/` | The built site, ready to serve |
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

## Status

| Part | State |
|---|---|
| Map in Turkish and English, table and GeoJSON to download | Working |
| Downloaders with checks | Working, except climate: those tables are copied from a separate project that is not published here |
| PostgreSQL/PostGIS database | Can be built from the open sources with Docker, tried on Windows only. Drought, water price and the sources we have no permission for stay empty. [Steps, in Turkish](belgeler/4-kurulum.md) |
| Question-answering agents (LangGraph, local models with Ollama) | Experimental: runs, but got 10 of 40 test questions right. In Turkish, tried on Windows only. [How it works](#how-it-works) |
| Automatic monthly update | Not started |

What comes next is in [ROADMAP.md](ROADMAP.md).

## Contributing

Corrections, translations, code and new ideas are all welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md). If you know one of these places and the map looks wrong, a [data error report](../../issues/new/choose) helps a lot.

## Sources and licences

- **Code:** [MIT](LICENSE).
- **Our own documents and map text:** [CC BY-NC 4.0](LICENSE-CONTENT.md). Credit us, no commercial use.
- **Data** is covered by neither of these. Each source keeps its own terms:
  - Hunger phases and area boundaries: [FEWS NET](https://fews.net/).
  - Water points: [WPdx](https://www.waterpointdata.org/). We treat it as CC BY-SA 4.0, so share anything derived from it under the same licence.
  - Population: [GHS-POP R2023A](https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE), 2025 estimate, European Commission Joint Research Centre, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We added the grid up by area, so the data has been changed.
  - [IPC](https://www.ipcinfo.org/) analyses, only in the optional database, not on the page: non-commercial use only, [CC BY-NC-SA 3.0 IGO](https://creativecommons.org/licenses/by-nc-sa/3.0/igo/).
  - Food prices: FEWS NET and WFP. District boundaries: OCHA and [geoBoundaries](https://www.geoboundaries.org/). Water points in Nigeria, in one question: GRID3.
  - Drought: contains modified Copernicus information. Neither the European Commission nor ECMWF is responsible for this use.

Full list, in Turkish: [KAYNAKLAR.md](KAYNAKLAR.md). None of these organisations has endorsed or supported this project. To cite the map, use "Cite this repository" on GitHub or [CITATION.cff](CITATION.cff).
