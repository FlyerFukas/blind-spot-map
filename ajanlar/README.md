# The agent team (experimental, 10 of 40)

[Back to the map](../README.md) · [Türkçe](README.tr.md)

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

It is built with [LangGraph](https://github.com/langchain-ai/langgraph) and runs on your own computer with [Ollama](https://ollama.com/). No question leaves your machine and no API key is needed.

## How good is it?

We test it on a separate set of questions that is not published, so that nobody, including the agents, can tune to it. First run, 31 December 2026:

| Questions | Correct | Needed to pass |
|---|---|---|
| Answer is in the data | 4 of 20 | 17 |
| The data cannot answer | 4 of 10 | 9 |
| Deliberately broken data | 2 of 10 | 9 |

The questions have to be in Turkish and it has been tried on Windows only.

The model is small and can write a query that counts the wrong thing. Read the note and the source under each answer, and check a number before you use it.

## Set it up

You need Python 3.11 or newer, Ollama, and the database (`python -X utf8 kod/veritabani/kur.py`, [steps in Turkish](../belgeler/4-kurulum.md)). In PowerShell:

```
cd ajanlar
python -m venv .venv-ajan
.venv-ajan\Scripts\python -m pip install -r requirements.txt -c requirements-kilit.txt
ollama pull qwen3.5:4b
.\sor.bat "Turkana'da en son su kaydı ne zaman?"
```

The model name is in `ajanlar/ayar.toml`. Without the database, data questions stop with a clear message.

**Document questions** are off until you add the texts yourself. `ajanlar/belge/izinler.txt` lists each guide with its link and licence and shows the file format. After adding them, run `ollama pull bge-m3` and `.venv-ajan\Scripts\python belge_dizini_kur.py`.
