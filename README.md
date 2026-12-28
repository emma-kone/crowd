# Crowd: a mini clinical data platform

Crowd turns a folder of raw patient CSV files into one clean, private dataset, then lets a researcher count patients without ever being able to see one.

**Research question.** How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?

**Answer: 66 patients.** Three computations agree: SQL on the clean data, SQL on the private data with shifted dates, and a separate pure Python recount of the raw files.

- [DESIGN.md](DESIGN.md) ([PDF](docs/DESIGN.pdf)): one page on the design, its limits, what was left out, and the AI log
- [docs/crowd-demo.mp4](docs/crowd-demo.mp4): short demo with captions and an AI voice ([elevenlabs.io](https://elevenlabs.io))

## Setup

You need Python 3.12 or newer. Node is not needed: the web interface is already built.

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS and Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Run

**1. One command on any folder** holding `patients.csv`, `conditions.csv`, `medications.csv` and `observations.csv` with the same columns:

```bash
python -m pipeline --data path/to/csv-folder
```

It takes about 30 seconds on the 1.9 million rows supplied and writes to `out/`:

| File | Content |
|---|---|
| `clinical_private.duckdb` | the clean, private dataset |
| `report.md`, `report.json` | the answer, the checks, and the number of rows per rule |
| `row_log.csv` | every rejected or removed row: file, line number, reason. Never the content, which could hold a name |

Nothing is published if the methods disagree or if a real identity is found in the outputs.

**2. The interface**

```bash
python -m api
```

Then open http://127.0.0.1:8000. It is in English and French.

**Optional: a local AI.** Install [Ollama](https://ollama.com), then start with:

```bash
python -m api --with-ai
```

The first run downloads the model (`llama3.2:3b`, about 2 GB) to that computer. It is never stored in this repository. Set `CROWD_AI_MODEL` to use another one. The AI does one thing: it translates everyday words the dictionary does not know. "Fragile bones" becomes a button for osteoporosis, and "medicine for cholesterol" a button for the statins. It picks a drug family, and the drugs of each family come from a fixed list (`api/reference/drug_families.csv`). It can be wrong, so nothing is used until the researcher clicks. It never counts, never changes data and never sees a patient. Without Ollama, everything else works the same.

**3. The bad inputs, in the terminal** (after step 1)

```bash
python -m demo
```

It prints the answer, then runs eight traps through the real code. Six are bad rows added to a folder of 60 invented patients: impossible date, unknown patient, another unit, wrong unit, `NaN`, and a patient name hidden in a drug field. Two are questions to the private dataset: singling out one person, and guessing by subtraction.

**4. The tests** (113, about 15 seconds)

```bash
python -m pytest -n auto
```

They need no download. They use a small invented folder of different patients with a different answer, so a hard-coded result would fail.

## How it works

```
CSV files > ingest > normalize > privacy > leak_check > out/ > api > web
              |          |          |           |
           bad lines   dates,    made-up IDs,  stops everything if a real
           with line   drugs,    shifted       name, address or ID number
           numbers     units     dates         is found in an output
```

| Folder | Role |
|---|---|
| `pipeline/` | `rules.py` lists every rule and its reason. `cohort.py` counts patients and decides which numbers may be shown. `recount.py` is the independent second answer. |
| `api/` | Counting API. It returns totals only: no route returns a patient or a row. `phrase.py` turns a sentence into criteria with a dictionary, not an AI model. `assistant.py` is the optional local AI. |
| `demo/` | The invented patients and the eight traps |
| `web/` | React interface. To change it: `cd web && npm install && npm run build` |

## Rules, and rows affected in the supplied data

| Rule | What happens | Rows |
|---|---|--:|
| Exact duplicate | removed, first copy kept | 1,249 |
| Wrong unit label (total protein and globulin labels swapped in 12,773 panels) | label corrected | 25,546 |
| Same unit written differently | spelling unified | 14,699 |
| Treatment that ends before it starts | end date blanked, start kept | 70 |
| Text result shared by fewer than 10 patients | text hidden | 2,233 |
| Patient aged 90 or over | birth date hidden | 521 |
| Race shared by fewer than 10 patients | grouped under "other" | 12 |
| Time of day (it repeats per patient, like a fingerprint) | removed, date kept | 1,850,370 |
| Drug name | brand, dose, salt and packaging removed | 371,210 |
| Dated after death, look-alike prescription, blank end date, blank visit | kept and counted, because they are real or normal | 105,673 |
| Impossible date, unknown patient, missing value, unknown unit, impossible value, `NaN`, hidden identity, malformed line | rejected, with the reason | 0 |

The supplied data has none of the faults in the last row. The tests and the demo create them.

A known but different unit is converted, not rejected. HbA1c in mmol/mol becomes `0.09148 x value + 2.152` %.

## Privacy

- Names, addresses, SSN, licence, passport, patient, visit and payer IDs become stable made-up IDs (HMAC-SHA256). The key is created on the first run in `.secret/`. **Never share or commit it**: with the key and a real ID, anyone can find that person's row.
- ZIP code, city, birthplace, coordinates and costs are dropped. They single people out.
- All dates of a patient move by the same 1 to 365 days, in all four files. Ages are computed before the shift.
- Any answer under 10 is refused, and 0 looks the same as 9. Gaps under 10 between two visible numbers are hidden too.
- `out/clinical_private.duckdb` still has one row per made-up patient. It stays on the server. Researchers only reach the API.

## Counting API

```bash
curl -X POST http://127.0.0.1:8000/api/count -H "Content-Type: application/json" \
  -d '{"criteria":[{"type":"diagnosis","codes":["44054006"]},{"type":"drug","names":["metformin"]}]}'
```

Criteria types are `diagnosis`, `drug`, `lab`, `age` and `sex`. All must hold at once. Interactive documentation is at `/docs`.

## Data

Coherent Data Set, MITRE, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The patients are synthetic. No data is included in this repository.
