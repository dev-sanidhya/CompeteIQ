# Architecture Notes

## Pipeline

1. `scripts/scrape_amazon.py`
2. `competeiq.scraper.scrape_all_brands()`
3. Raw product and search markdown are saved under `data/raw/`
4. Interim tabular extracts are saved under `data/interim/`
5. `scripts/build_dataset.py` converts interim extracts into processed analytical tables
6. `app.py` launches the Streamlit UI backed by `data/processed/`

## Extraction strategy

- Search-result parsing is regex-based against proxied Amazon markdown pages.
- Product enrichment uses product-page markdown to capture:
  - selling price
  - list price
  - discount
  - rating
  - review count
  - size/material metadata
  - visible review snippets
  - visible aspect mention counts

## Analytical layers

- Brand summary
- Product summary
- Review-level sentiment labels
- Aspect-level sentiment
- Agent insights

## Why this design

- It is reproducible from a locked environment where Amazon blocks direct requests.
- It keeps the full assignment flow inside one codebase.
- It avoids opaque black-box scoring and stays easy to inspect during evaluation.
