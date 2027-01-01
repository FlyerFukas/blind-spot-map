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

[DEVELOPERS.md](DEVELOPERS.md) shows where everything is and has a recipe for text, colours, the freshness limit, a new country and a new water source.

Edit the files in `harita/`, never the ones in `docs/`. Your build goes to `yayin/izinli/`, which git ignores. Please leave `docs/` out of your pull request, the maintainer rebuilds it after merging.

### When the numbers do not match

The build compares its counts with the ones measured on 30 December 2026 and stops with `SAYILAR TUTMUYOR` if they differ. The downloader always takes the newest FEWS NET assessment, so once a newer one is out this will happen to everyone, without any mistake of yours. If you only want to see a text or style change, you can update `BEKLENEN` in `kod/birlestir/kaynaklar.py` locally. Do not include that in a pull request unless you can explain what changed in the source.

## Fix a translation or a sentence

The page text is in `harita/metin.toml`, Turkish and English side by side. How to change it and see the result: [Change the text](DEVELOPERS.md#change-the-text). Please do not use long dashes, a test checks for them.

## Report a data error

Use the "Data error" issue form. Give the area code or the link you get after clicking an area (the part after `#`), what the map says, and how you know it is different.

We do not correct source records by hand. If WPdx or FEWS NET has it wrong, the fix belongs there, and we can note it in `belgeler/3-veri-kusurlari.txt`. If we read the source wrongly, that is our bug.

Do not post names, phone numbers or other personal details of people at a water point.

## Add a country or a water source

Please open an issue first. The steps are in [DEVELOPERS.md](DEVELOPERS.md#add-a-country).

**For a water source, permission comes first.** If a licence sets conditions, or two pages state different ones, we publish only if we can meet the stricter one. If the owner refused, or has not answered yet, we do not publish, and we do not keep a downloader for it here either. Open an issue with the link to the licence before you write code. Until that is settled, do not put its data, counts or summaries in an issue, a pull request or a commit.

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
