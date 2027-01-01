# Built with

What this project is made of, and where to find each part. Only things that are in the code today are listed.

Some of the ideas come from "Building AI Agents and Agentic Workflows", an IBM course on Coursera. The code is our own. IBM and Coursera have no part in this project and have not reviewed or endorsed it.

The map does not use any AI model. The agents are a separate, optional part.

## From the course

| Technology or method | What it does here | Where | Course topic |
|---|---|---|---|
| LangGraph | Runs the agent team as a graph: fixed steps, branches and a limit on the number of steps | `ajanlar/ekip/akis.py` | LangGraph basics |
| Routing | Sends a question to the data path or the document path, or says it was not understood | `ajanlar/ekip/yonlendirici.py` | Workflow patterns |
| Typed output with Pydantic | The model must answer in a fixed shape. If it does not, it is asked once more. The area cards on the map are checked the same way, without a model | `ajanlar/ekip/model.py`, `ajanlar/ekip/bicim.py`, `kod/birlestir/karne.py` | Structured output |
| SQL agent | The model writes a query from a question. It can only read | `ajanlar/ekip/sql.py` | SQL agents |
| Model proposes, code runs | The model never touches the database. Code checks the query, then runs it | `ajanlar/ekip/sqlkapi.py`, `ajanlar/ekip/vt.py` | Manual tool calling |
| Try, look, try again | A query that fails goes back to the model with the reason, at most five tries | `ajanlar/ekip/sql.py` | ReAct |
| Reflection | A critic reads the draft and can send it back, at most twice | `ajanlar/ekip/elestirmen.py` | Reflection |
| Hybrid search | Finds passages by keyword and by meaning, then merges the two lists | `ajanlar/ekip/arama.py`, `ajanlar/ekip/belge.py` | Retrieval (RAG) |
| Human approval | The graph pauses and waits for a person. Without a clear "evet" (yes) nothing is saved | `ajanlar/ekip/onay.py` | Human in the loop |

The course shows human approval with other frameworks. Here it is built with LangGraph's `interrupt`.

## What we added

| Part | What it does here | Where |
|---|---|---|
| Local models with Ollama | Questions are answered on your own computer, with no API key | `ajanlar/ayar.toml`, `ajanlar/ekip/model.py` |
| Number check | Code looks for every number in an answer in the query results. Numbers it cannot find go back as an objection | `ajanlar/ekip/bicim.py` |
| Approval lock | The decision is written to a log, and code refuses to save an answer that was not approved or was changed afterwards | `ajanlar/ekip/kapi.py` |
| Query gate (SQLGlot) | Allows a single `SELECT` on a short list of views and rejects everything else | `ajanlar/ekip/sqlkapi.py` |
| Read-only database user | A second lock behind the gate: the database itself refuses to write | `kod/veritabani/sql/3_yetki.sql` |
| Source log | Each raw file gets a note with its address, licence, date, checksum and known faults | `kod/indir/ortak.py` |
| Spatial join (GeoPandas) | Places each water point in its hunger area | `kod/birlestir/karne.py` |
| Population grid | Adds up GHS-POP cells inside each area, using the finer grid along the borders | `kod/temizle/nufus.py` |
| Drought per area | The SPEI-12 value of 12 months, moved from districts to hunger areas by share of land | `kod/temizle/kuraklik.py`, `kod/temizle/sql/5_iklim.sql` |
| Colours | Combination 307 from Sanzo Wada's "A Dictionary of Color Combinations" (1930s), found with the [open dataset](https://github.com/mattdesl/dictionary-of-colour-combinations) by Matt DesLauriers and adjusted for contrast | `harita/stil.css` |
| Statistical check in R | Tests whether the comparisons hold inside each country, with our own packages [categorical-data-analysis](https://github.com/FlyerFukas/categorical-data-analysis) and [nonparametric-tests](https://github.com/FlyerFukas/nonparametric-tests). They are installed separately and have their own licence (PolyForm Noncommercial) | `kod/cozumleme/kiyas.R` |
| PostgreSQL and PostGIS | Optional database in Docker, in three layers: raw, cleaned, ready to read | `kod/veritabani/`, `kod/temizle/sql/` |
| Tests with broken data | Data is damaged on purpose to see whether the database build stops | `test/test_veritabani.py` |
| Data warnings | Rows that were dropped or corrected are listed in a view, so that answers can mention them | `kod/veritabani/sql/1b_uyarilar.sql` |
| Stop when numbers change | The site is not written if the counts differ from the ones we measured | `kod/birlestir/uret.py` |
| Permission switch | Only sources listed as cleared go into the public site | `ayar/yayin.toml`, `kod/birlestir/uret.py` |
| Static site in two languages | Plain HTML, CSS and JavaScript, no server and no map library. Visible keyboard focus, labels for screen readers, less motion if you ask for it | `harita/` |

## The agents

**Experimental: 10 of 40 test questions were answered correctly.** That is a fail. The test questions are not published. Details are in the [README of the agent team](ajanlar/README.md).

The chat model is `qwen3.5:4b`, search by meaning uses `bge-m3`. Both run locally.

| Agent | Job | Model or code | File in `ajanlar/ekip/` |
|---|---|---|---|
| Router | Decides which path a question takes | Model, code finds the place names | `yonlendirici.py` |
| Data checker | Looks at how old or incomplete the data is, for every question. Can say "the data cannot answer this" | Mostly code, the model only helps to classify the request | `denetci.py` |
| SQL agent | Answers data questions with a query | Model writes, code checks and runs | `sql.py` |
| Document agent | Finds the sentence that answers a question and quotes it. Off until you add the texts | Code searches, the model only picks sentence numbers | `belge.py` |
| Warning check | Adds data problems that affect the answer | Code | `uyari.py` |
| Writer | Turns the result into sentences | Model, code adds the notes on age and gaps | `yazar.py` |
| Critic | Looks for numbers without a source and for claims that go too far | Code for numbers, model for the rest | `elestirmen.py` |
| Approval | Asks a person before an answer is saved | Code, the decision is yours | `onay.py` |

## Planned, not built

A chart agent (dropped, the map already does this job) and a team of agents that writes a monthly report (postponed).

The course also covers CrewAI, AG2 and BeeAI. None of them is used in this project.
