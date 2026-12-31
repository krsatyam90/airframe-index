# Airframe Index

[![Archive checks](https://github.com/krsatyam90/airframe-index/actions/workflows/check.yml/badge.svg)](https://github.com/krsatyam90/airframe-index/actions/workflows/check.yml)

I started with a simple question. If a spreadsheet says **FLPRN LH** and a drawing says **C21**, how do I know they refer to the same part?

For this demo, the answer depends on the aircraft and revision. Pick **787-8 / B** and either search leads to the left flaperon. Switch to **787-8 / A** and C21 has no match. Search for just **flaperon** and the desk asks which side you mean.

**All part numbers, descriptions, drawings and revisions are fictional.** This independent project uses Boeing 787-8 and 787-9 as example model labels. Never use the results for maintenance, engineering decisions or ordering parts.

## Run the demo

From the repository root with Docker installed, run

```sh
docker build -t airframe-index .
docker run --rm -p 127.0.0.1:8000:8000 airframe-index
```

Open [the parts desk](http://127.0.0.1:8000). Open any numbered citation to inspect its source. Choose **Compare with A** to see the previous catalogue values. The JSON export includes the retrieved text and source locations. Preview links refer to the running index.

For a native install, use Python 3.12 and Tesseract with English language data on PATH. On Ubuntu, install OCR with `sudo apt install tesseract-ocr`. In a fresh virtual environment, run

```sh
python -m pip install -r requirements.txt
python -m uvicorn app:app
```

The first native launch generates four small archives from [parts.csv](parts.csv). Each has an Excel catalogue, a six-page manual, six schematic drawings and a scanned register. Run `python sample.py` to rebuild the generated files after editing the seed.

## Try a drawing

Save [example.png](example.png), select **787-8 / B** and choose **Search image**. The label should resolve to `DEMO-8B-21`. Expand the register citation to compare the OCR output against the scan.

<img src="example.png" width="540" alt="Fictional left flaperon drawing with the callout C21">

| Search | What to check |
| --- | --- |
| FLPRN RH | Right flaperon, manual page 2 |
| lift dump | Suggested match from the manual text |
| flaperonn | Spelling suggestions, with a choice of sides |
| DEMO-9B-21 | No match until you select the 787-9 |

## How the lookup works

I kept the agents small so I could test where a wrong answer entered the workflow.

1. **Resolve.** A separate index for each model and revision keeps other revisions out of the ranking. Catalogue names, aliases and identifiers take priority. Character TF-IDF and string similarity produce suggestions that require a click.
2. **Retrieve.** The index links PDF pages and OCR records by part number or a drawing and callout pair. Image queries use Tesseract. When no digits are readable, the desk can suggest similarly aligned drawing pages using normalised pixel features. It cannot identify a physical component from a photograph.
3. **Verify.** A drawing preview requires a single drawing with all three identifiers. Missing or inconsistent evidence produces a partial result. Technical correctness still requires independent review.
4. **Write.** The default answer combines catalogue fields with a retrieved manual sentence and numbered citations. Optionally start a local Ollama server with a model already installed and run `OLLAMA_MODEL=qwen2.5:7b python -m uvicorn app:app` natively. The model can select sentence IDs only. Invalid output or a timeout falls back to TF-IDF.
5. **Compare.** Only an explicit comparison reads a second revision. It joins on the stable component key within the selected model and shows changed fields separately.

## Index another archive

Use trusted files you have permission to process. Keep them outside the repository. Start with a copy of a generated model folder and set `AIRFRAME_ROOT=/path/to/archive` before launching. The folder layout is `<archive>/<model>/<revision>/`. Restart after changes.

- **catalog.xlsx** needs an active sheet with headers `key, name, aliases, system, number, drawing, callout`. Store identifiers as text. Use unique keys and part numbers within each revision and separate aliases with a pipe.
- **Manual.pdf** provides descriptions. Include the part number, drawing and callout on the same page with a description in complete sentences. **Drawings.pdf** uses the same identifiers on each drawing.
- Other PDFs, PNGs and JPEGs in nested folders are supporting records. OCR runs on images and PDF pages without embedded text. Poor scans, complex column layouts and mixed text/image PDFs can miss links.

This is a single-user local prototype. It holds page images in memory and trusts folder labels. It has no user authentication or document-level permissions. Keep it on localhost. The demo identifier parser recognises DEMO, FIG and C codes. Adapt it and the document rules before evaluating a different notation scheme.

## Check the results

Run `python -m unittest -v` on the demo. The tests cover 96 exact lookups across 24 rows, OCR, ambiguous queries, revision isolation, missing evidence and the optional writer with mocked responses. Accuracy on real archives remains unmeasured.

[GitHub Actions](https://github.com/krsatyam90/airframe-index/actions) also runs Chromium at 390 and 1360 pixels. For the API, see [the local interactive docs](http://127.0.0.1:8000/docs).
