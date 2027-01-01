# Roadmap

What is open, in no strict order and without dates. If you want to take one, open an issue so two people do not do the same work.

## Status

| Part | State |
|---|---|
| Map in Turkish and English, table and GeoJSON to download | Working |
| Downloaders with checks | Working, except climate: those tables are copied from a separate project that is not published here |
| PostgreSQL/PostGIS database | Can be built from the open sources with Docker, tried on Windows only. Drought, water price and the sources we have no permission for stay empty. [Steps, in Turkish](belgeler/4-kurulum.md) |
| Question-answering agents (LangGraph, local models with Ollama) | Experimental: runs, but got 10 of 40 test questions right. In Turkish, tried on Windows only. [More](ajanlar/README.md) |
| Automatic monthly update | Not started |

## In progress

- **Database.** PostgreSQL and PostGIS, so the same data can be queried with SQL. The code is here and builds from the open sources. Our own version also uses climate tables and other data that are not published here. It has only been tried on Windows.
- **Agent team.** A group of small agents, built with LangGraph and local models through Ollama, that answers questions from the database, shows its source and says so when the data cannot answer. The code is in `ajanlar/`. Known bug: on the database built from the open sources, asked how many water point records Somalia has, it answered 199, the number of areas, instead of none. It failed its first test with 10 of 40 correct ([results](ajanlar/README.md)). It often says the data cannot answer when it can, returns a list instead of one number, and misses broken data. Improving this is the most useful place to help.

## Open

- **A sixth country.** South Sudan is the first candidate. Steps are in [DEVELOPERS.md](DEVELOPERS.md#add-a-country).
- **Automatic monthly update.** Download, compare with the previous month, build, and warn when something breaks. Today all of this is started by hand.
- **Drought data further back.** The three-month drought values we hold start in December 2025, so we cannot compare with the year before.
- **More water sources.** The map uses only WPdx. Any other source needs clear permission first, see [CONTRIBUTING.md](CONTRIBUTING.md#add-a-country-or-a-water-source).

## Good first tasks

- Run the agent team in `ajanlar/` with another local model, or on macOS or Linux, and tell us what changed.
- Follow the setup steps on macOS or Linux and tell us where they fail. Nobody has tried a full rebuild there.
- Add an English line to the message that stops the build when the numbers do not match (`denetle` in `kod/birlestir/uret.py`).
- Read the English page and fix sentences that sound odd (`harita/metin.toml`).
- Translate one of the Turkish documents in `belgeler/` into English. `6-sinirliliklar.txt` (limits) would help readers most.
- Check a district you know and report what the map gets wrong.
- Try the page with a screen reader or only a keyboard and report what gets in the way.
