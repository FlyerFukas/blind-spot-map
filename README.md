# Blind Spot Map

A map of where hunger is at crisis level but the shared water point records are old or missing, in Kenya, Ethiopia, Somalia, Uganda and Nigeria.

### [Open the live map](https://flyerfukas.github.io/blind-spot-map/en/)

[![Tests](https://github.com/FlyerFukas/blind-spot-map/actions/workflows/tests.yml/badge.svg)](https://github.com/FlyerFukas/blind-spot-map/actions/workflows/tests.yml) [![Code licence: MIT](https://img.shields.io/badge/code-MIT-blue)](LICENSE) [![Live map](https://img.shields.io/badge/map-live-b5401f)](https://flyerfukas.github.io/blind-spot-map/en/) [![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25871405-blue)](https://doi.org/10.5281/zenodo.25871405)

[Türkçe](README.tr.md)

[![A short recording of the map: 772 dots by the year of their latest water record, with the last three years empty, then the map, Somalia, and the card of one area with no record](images/demo-en.gif)](https://flyerfukas.github.io/blind-spot-map/en/)

| 2,589 | 772 | 0 |
|:---:|:---:|:---:|
| areas in five countries | of them with hunger at crisis level | of those 772 with a WPdx record from the last 3 years |

About 61 million people live in those 772 areas. That is everyone who lives there, not the number of people who are hungry.

Hunger: FEWS NET, October 2026. Water points: WPdx, measured on 30 December 2026. Population: GHS-POP, 2025 estimate.

## Why I built this

I took IBM's course on AI agents to put a more formal base under what I had learned from my own projects, and to learn about agents, which I did not know well. I also wanted to learn how to use AI for work that helps people.

I chose hunger and water because technology, AI systems and robots keep advancing, and people still go hungry and thirsty. I want this map to draw attention to that.

## What it shows

For every area the map puts two things side by side: how severe hunger is, and how old the water point records are. Where hunger is at crisis level and the records are old or missing, we call it a **blind spot**.

WPdx is the shared, open database of water points. For 488 of the 772 areas in crisis it has no record at all, and 166 of those are in Somalia.

**Where it overlaps.** In 388 of the 772 areas October 2025 to September 2026 was also severely dry. In 236 of those WPdx has no water record at all, and about 17 million people live there. 108 of the 236 are in Somalia. Nigeria is not in this count, because its drought values do not agree with independent rainfall data. Each area card shows hunger, drought, records and population together.

**Are records worse in crisis areas?** Yes, overall: 18% of them have a record from the last 10 years, against 33% of the other areas. The gap shows in Kenya, Uganda and Nigeria, and Ethiopia shows the opposite. We tested this with two of our own R packages, [categorical-data-analysis](https://github.com/FlyerFukas/categorical-data-analysis) and [nonparametric-tests](https://github.com/FlyerFukas/nonparametric-tests): [script](kod/cozumleme/kiyas.R), [results in Turkish](kod/cozumleme/sonuc.txt). Without Somalia, which has no records, the shares are 22% and 34%. This does not show that one causes the other.

## What it does not show

- **It does not show thirst.** It shows the age of the records. No record does not mean no water, and a fresh record does not mean water is flowing today.
- For water it looks only at WPdx. Data from some organisations is missing because permission was refused or is still pending.
- The drought value (SPEI-12) does not measure crop loss. It comes from districts, so it is coarse in Ethiopia, and there is no value for Nigeria.
- It does not say why people are hungry or how many they are, and it does not predict anything.
- The population is an estimate, not a count. It is not reliable in areas smaller than 25 square kilometres, mostly towns.
- It should not be used on its own to decide where aid goes.

More in Turkish: [limits](belgeler/6-sinirliliklar.txt), [known data problems](belgeler/3-veri-kusurlari.txt).

## How it works

```mermaid
flowchart TD
    F["FEWS NET<br/>hunger phases, area boundaries"] --> D
    W["WPdx<br/>water points"] --> D
    G["GHS-POP<br/>population grid"] --> D
    K["Copernicus<br/>drought, SPEI-12"] --> D
    D["Download and check<br/>a record is kept for every file"]
    D --> J["Join<br/>water points, people and drought per area"]
    J --> C{"Do the counts match<br/>the measured ones?"}
    C -- yes --> M["Map, table, GeoJSON"]
    C -- no --> S["Build stops"]
    D -. optional .-> T["Clean, with prices and IPC added<br/>rules and tests in SQL"]
    T -.-> P[("PostgreSQL + PostGIS")]
    P -.-> A["Agent team<br/>experimental"]
```

The map is a static site. The dotted path is optional: a database you can build on your own computer, and a team of agents that answers questions about it. **The agents are experimental and got 10 of 40 test questions right**, and the map does not use them. [More about the agents](ajanlar/README.md) · [What everything is built with](BUILT_WITH.md)

## Build on it

- **Use the data.** One [CSV](https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.csv) or [GeoJSON](https://flyerfukas.github.io/blind-spot-map/indir/blind-spot-regions.geojson) with [English columns](DEVELOPERS.md#use-the-data-in-your-own-project). To try it in your browser, [open the notebook in Colab](https://colab.research.google.com/github/FlyerFukas/blind-spot-map/blob/main/examples/first-look.ipynb).
- **Change the site.** Short recipes for [text](DEVELOPERS.md#change-the-text), [colours](DEVELOPERS.md#change-colours-and-layout) and the [freshness limit](DEVELOPERS.md#change-the-freshness-limit).
- **Add a country.** It works where there is FEWS NET hunger data. [Steps](DEVELOPERS.md#add-a-country)

The code has Turkish names. [DEVELOPERS.md](DEVELOPERS.md) explains them in English and shows which file does what.

## Quick start

Python 3.12 or newer is enough, with no packages and no keys:

```
git clone https://github.com/FlyerFukas/blind-spot-map.git
cd blind-spot-map
python -X utf8 kod/birlestir/uret.py --ac
```

Your browser opens the Turkish page, English is at http://localhost:8765/en/. On macOS and Linux you may have to type `python3`. To rebuild the site from the raw data, see [DEVELOPERS.md](DEVELOPERS.md#with-and-without-the-raw-data).

## Contributing

Corrections, translations, code and ideas are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md), pick a [good first issue](../../issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22), or see what is open in the [roadmap](ROADMAP.md). If you know one of these places and the map looks wrong, a [data error report](../../issues/new/choose) helps a lot.

## Sources and licences

- **Code:** [MIT](LICENSE).
- **Our own documents and map text:** [CC BY-NC 4.0](LICENSE-CONTENT.md). Credit us, no commercial use.
- **Data** is covered by neither of these. Each source keeps its own terms:
  - Hunger phases and area boundaries: [FEWS NET](https://fews.net/).
  - Water points: [WPdx](https://www.waterpointdata.org/). We treat it as CC BY-SA 4.0, so share anything derived from it under the same licence.
  - Population: [GHS-POP R2023A](https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE), 2025 estimate, European Commission Joint Research Centre, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We added the grid up by area, so the data has been changed.
  - [IPC](https://www.ipcinfo.org/) analyses, only in the optional database, not on the page: non-commercial use only, [CC BY-NC-SA 3.0 IGO](https://creativecommons.org/licenses/by-nc-sa/3.0/igo/).
  - Food prices: FEWS NET and WFP. District boundaries: OCHA and [geoBoundaries](https://www.geoboundaries.org/). Water points in Nigeria, in one question: GRID3.
  - Drought: derived from Copernicus ERA5-Drought data and transferred to the areas by us with geoBoundaries district boundaries. Boundaries for Ethiopia come from Open Africa and Code for Ethiopia, licence ODbL 1.0. Contains modified Copernicus information. Neither the European Commission nor ECMWF is responsible for this use.

Full list, in Turkish: [KAYNAKLAR.md](KAYNAKLAR.md). None of these organisations has endorsed or supported this project. To cite the map, use "Cite this repository" on GitHub or [CITATION.cff](CITATION.cff). The DOI [10.5281/zenodo.25871405](https://doi.org/10.5281/zenodo.25871405) always leads to the latest version.
