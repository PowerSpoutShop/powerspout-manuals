# PowerSpout manuals

The source of **[manuals.powerspout.com](https://manuals.powerspout.com)**: install manuals, guides, case studies and videos for PowerSpout micro-hydro turbines and the React Pump.

## What's here

| Folder | What it holds |
|---|---|
| `docs/` | The site's pages, in Markdown. The section pages are generated (see below), and the home page is written by hand. |
| `docs/pdf/` | The PDFs of the manuals, as published. |
| `inventory/` | `document-index.csv`: every link on the old document index page. `pdf-files.csv`: each Drive file and the name it's saved under. `changes.csv`: Drive files fetched from another copy, or replaced by a page on powerspout.com. |
| `tools/` | `fetch_pdfs.py` downloads the PDFs. `build_pages.py` writes the section pages from the inventory. `check_links.py` checks that no link is broken. |
| `zensical.toml` | Site settings, built with [Zensical](https://zensical.org). |

## Preview the site on your own computer

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\zensical serve
```

Then open http://localhost:8000.

## Changing the document lists

The section pages are generated, so don't edit them by hand. Change the inventory, or `PAGES` in `tools/build_pages.py`, then run:

```
python tools/build_pages.py
```

## Publishing

Every change accepted into `main` is checked and published automatically by `.github/workflows/publish.yml`. A broken link to a PDF stops it.

Found a mistake in a manual? Use the edit button at the top of any page, or contact [PowerSpout](https://www.powerspout.com).
