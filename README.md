# axion

## 1. Purpose

This program reads the documents of a company.
It compares the documents with a list of sustainability objectives.
For each objective and each year (2024 and 2025), it gives one decision:

- `met`
- `not met`
- `needs review`

It also gives the document that proves the decision.
When it is not sure, it gives `needs review`.
An expert must then examine that row.

## 2. Requirements

- Python 3.14 or later.
- `pdftotext` and `pdftoppm` (Poppler).
- `tesseract`. For Dutch and French scans, install the `nld` and `fra` language packs.
- One of these two model backends:
  - An Anthropic API key. The program then uses Claude Opus 5.5.
  - The Codex CLI, logged in (`codex login`). If no Anthropic key is set, the program uses `codex exec` with the model `gpt-6-luna`.
- An OpenRouter API key. This key is optional. It enables the second check by Jev.

## 3. Installation

1. Make a virtual environment:

   ```
   uv venv -p 3.14 /Users/alexander/pyenvs/axion_lab
   ```

2. Install the dependencies:

   ```
   VIRTUAL_ENV=/Users/alexander/pyenvs/axion_lab uv pip install anthropic openpyxl pytest inline-snapshot
   ```

3. Set the Anthropic key, or skip this step to use the Codex CLI:

   ```
   export ANTHROPIC_API_KEY=<your key>
   ```

4. If you want the Jev check, set the OpenRouter key:

   ```
   export OPENROUTER_API_KEY=<your key>
   ```

## 4. Operation

Put the task files in the folder `task/`. They are not in this repository.
Run the program with three arguments.
The arguments are the objectives file, the dataroom folder and the output file.

```
/Users/alexander/pyenvs/axion_lab/bin/python -m axion task/objectives.md task/dataroom out.csv
```

The program writes one CSV file.
The file has one row for each objective and year.
The columns are:

| Column | Content |
|---|---|
| `objective_no` | The number of the objective. |
| `year` | The data year. |
| `status` | `met`, `not met` or `needs review`. |
| `value` | The measured value or the fact that decides the row. |
| `proving_document` | The file names of the documents that prove the decision. |
| `confidence` | A number from 0 to 1. |
| `reason` | A short explanation of the decision. |

The file `colvea_results.csv` is the output for the 10 Colvea objectives. The model was `gpt-6-luna` through the Codex CLI, with the Jev check.

## 5. How the program works

### 5.1 Read the documents

The program reads all PDF, Excel, CSV, text and Markdown files in the dataroom folder.

- For a PDF with text, it uses `pdftotext`.
- For a scanned PDF, it uses OCR with `tesseract`.
- For an Excel file, it reads each sheet and each row. It keeps the value, the formula and the comments of each cell.

The program keeps the text in a cache.
The second run does not read the files again.

### 5.2 Make the decision

The program sends all the documents and one objective to the model: Claude Opus 5.5, or `gpt-6-luna` through the Codex CLI.
It does this one time for each objective.
The documents stay in the prompt cache.
Thus, the second and subsequent objectives cost less.

Claude gives these data for each year:

- the status,
- the value,
- the proving documents,
- a quote from one document,
- the type of that document,
- a confidence and a reason.

### 5.3 Do the checks

The program does these checks in code.
If a check fails, the program changes the status to `needs review`.

1. The proving document must be in the dataroom.
2. The quote must be in the document that Claude names. This check finds invented evidence.
3. A `met` row must not rely only on a statement by the company. Examples of such statements: a questionnaire, a fact sheet, a draft.
4. The confidence must be 0.6 or more.

### 5.4 Get a second opinion from Jev

If you set the OpenRouter key, Jev (`typesafe/jev-1.14`) reads each document alone.
For each year, Jev gives the probability that the document shows the objective as met.
Jev cannot change a decision to `met` or to `not met`.
Jev can only change a decision to `needs review`:

- A `met` row goes to review if all cited documents get a probability less than 0.2.
- A `not met` row goes to review if one document gets a probability of 0.9 or more.

## 6. Results of the Jev check

We tested Jev on the Colvea dataroom. The results are:

- As the only judge, Jev gave 2 incorrect decisions of 4 on the dev answers. Objective 1 for 2024 was `met`, but the correct answer is `not met`.
- As a second check after `gpt-6-luna`, Jev changed no row.
- Jev gives no explanation and no values. Thus, an expert cannot check its decision, and Jev cannot be the only judge.
- Jev is useful as a per-document relevance score. It is not useful as a judge for objectives that need more than one document.

## 7. Tests

Run the unit tests and the integration tests:

```
/Users/alexander/pyenvs/axion_lab/bin/python -m pytest -q
```

The system test compares the result with `task/dev_answers.csv`.
This test uses the paid API.
To run it, set `AXION_SYSTEM_TEST=1`:

```
AXION_SYSTEM_TEST=1 /Users/alexander/pyenvs/axion_lab/bin/python -m pytest -q tests/system
```

## 8. Limits

- The program uses only the years 2024 and 2025.
- The objectives file must have headings in this format: `### <number>. <title>`.
- If tesseract has only the English language pack, the quality of OCR for Dutch and French scans can be low.
- The program sends all the documents in one request. A very large dataroom can be too large for the model.
