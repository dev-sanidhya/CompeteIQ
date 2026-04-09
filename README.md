# CompeteIQ

CompeteIQ is a competitive intelligence dashboard for luggage brands selling on Amazon India. It collects product-listing data, extracts visible review snippets from product pages, scores sentiment, surfaces theme-level findings, and presents the results in an interactive Streamlit dashboard.

This submission is built against the Moonshot AI Agent Internship assignment brief in `C:\Users\shish\Downloads\moonshot_ai_agent_intern_assignment.pdf`.

## What the dashboard answers

- Which brands sit in premium vs value-focused price bands
- Which brands lean hardest on discounting
- Which brands win on sentiment relative to price
- What customers repeatedly praise and complain about
- Which products show aspect-level risk on wheels, handle, material, zipper, size, durability, and lock

## Data scope

- Brands tracked: `Safari`, `Skybags`, `American Tourister`, `VIP`, `Aristocrat`
- Products tracked: `50` total, `10` per brand
- Visible reviews analyzed: `291`
- Source: Amazon India search and product pages, fetched through the `r.jina.ai` text proxy for reproducible scraping from this environment

The cleaned dataset committed to the repo lives in [`data/processed/products.csv`](data/processed/products.csv), [`data/processed/reviews.csv`](data/processed/reviews.csv), [`data/processed/brand_summary.csv`](data/processed/brand_summary.csv), [`data/processed/product_summary.csv`](data/processed/product_summary.csv), [`data/processed/aspect_sentiment.csv`](data/processed/aspect_sentiment.csv), and [`data/processed/agent_insights.csv`](data/processed/agent_insights.csv).

## Stack

- Python
- Requests + regex-based extraction
- Pandas + NumPy
- Plotly
- Streamlit

## Repo structure

```text
competeiq/
  analytics.py        sentiment, themes, summaries, agent insights
  config.py           paths and scrape settings
  dashboard.py        Streamlit UI
  data_loader.py      cached processed-data loader
  scraper.py          Amazon India search/product page extraction
scripts/
  scrape_amazon.py    scrape raw/interim artifacts
  build_dataset.py    build processed analytical dataset
data/processed/       cleaned dataset used by the dashboard
app.py                Streamlit entrypoint
```

## Setup

```bash
python -m pip install -r requirements.txt
python scripts/scrape_amazon.py
python scripts/build_dataset.py
python -m streamlit run app.py
```

If `data/interim/*.csv` already exists, `build_dataset.py` reuses those files instead of re-scraping.

## Dashboard views

### Overview

- KPI cards for brands, products, reviews, and average sentiment
- Price vs sentiment scatter to show who wins relative to price
- Price-band mix chart to expose premium vs mass-market positioning
- Agent Insights cards that surface non-obvious conclusions

### Brand Comparison

- Side-by-side comparison of average price, discount, rating, review volume, sentiment, and value score
- Top praise themes and complaint themes per brand
- Repetition risk proxy from duplicate visible review text

### Aspect Lens

- Aspect-level heatmap across wheels, handle, material, zipper, size, durability, lock, and value
- Negative-mention table to spot hidden product quality risk

### Product Drilldown

- Product-level pricing, rating, discount, and sentiment
- Theme summary for praise vs complaints
- Aspect scores for the selected product
- Visible review snippet table with sentiment labels

## Sentiment and insight methodology

### Review ingestion

- Search results are scraped brand-by-brand from Amazon India.
- Product pages are fetched for each sampled ASIN.
- Because dedicated review pages trigger sign-in walls in this environment, the pipeline extracts visible review snippets and aspect mentions directly from the product page.

### Sentiment scoring

- Each visible review snippet is normalized and scored using a lightweight positive/negative lexicon.
- Brand and product sentiment scores are the mean of snippet-level scores.
- Sentiment labels are bucketed into `Positive`, `Neutral`, and `Negative`.

### Theme extraction

- High-frequency non-stopword tokens are extracted separately from positive and negative snippets.
- These tokens are surfaced as top praise themes and complaint themes.

### Aspect analysis

- Aspect scores are computed for wheels, handle, material, zipper, size, durability, lock, and value.
- Amazon’s visible aspect-mention counts on product pages are merged where present to enrich the signal.

### Value-for-money score

- Value score blends rating, relative price position, and discount intensity.
- It is intended as a directional comparative metric, not a financial truth metric.

### Agent Insights

- The app automatically generates five insight cards based on brand-level and product-level anomalies:
  - value leader
  - premium positioning
  - discount dependence
  - durability risk
  - rating vs sentiment mismatch

## Architecture

```mermaid
flowchart LR
    A["Amazon India search pages"] --> B["Search parser"]
    C["Amazon India product pages"] --> D["Product parser"]
    B --> D
    D --> E["Interim raw CSVs"]
    E --> F["Analytics pipeline"]
    F --> G["Processed dataset CSVs"]
    G --> H["Streamlit dashboard"]
```

## Limitations

- Amazon blocks direct automated requests from this environment, so scraping is routed through a text proxy.
- Dedicated review pages are sign-in gated here. The dataset therefore uses visible review snippets embedded on product pages rather than full review pagination.
- Theme extraction is lexical and intentionally lightweight. It is interpretable and reproducible, but less nuanced than an LLM-based synthesis pipeline.
- Brand results on Amazon search can include adjacent brands. The scraper filters by local result context, but some marketplace noise is still possible.

## Future improvements

- Add Playwright-based authenticated review pagination if a browsing session is available
- Replace lexical sentiment with a stronger review classifier or aspect sentiment model
- Add time-series price tracking across repeated scrapes
- Add suspicious review clustering and richer anomaly detection
- Deploy the app publicly on Streamlit Community Cloud or Vercel
