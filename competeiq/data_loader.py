from __future__ import annotations

from functools import lru_cache
import json

import pandas as pd

from competeiq.config import PROCESSED_DIR


@lru_cache(maxsize=1)
def load_dataset() -> dict[str, pd.DataFrame]:
    products = pd.read_csv(PROCESSED_DIR / "products.csv")
    reviews = pd.read_csv(PROCESSED_DIR / "reviews.csv")
    brand_summary = pd.read_csv(PROCESSED_DIR / "brand_summary.csv")
    product_summary = pd.read_csv(PROCESSED_DIR / "product_summary.csv")
    aspect_sentiment = pd.read_csv(PROCESSED_DIR / "aspect_sentiment.csv")
    agent_insights = pd.read_csv(PROCESSED_DIR / "agent_insights.csv")
    metadata = json.loads((PROCESSED_DIR / "metadata.json").read_text(encoding="utf-8"))

    return {
        "products": products,
        "reviews": reviews,
        "brand_summary": brand_summary,
        "product_summary": product_summary,
        "aspect_sentiment": aspect_sentiment,
        "agent_insights": agent_insights,
        "metadata": metadata,
    }


def dataset_exists() -> bool:
    required = [
        "products.csv",
        "reviews.csv",
        "brand_summary.csv",
        "product_summary.csv",
        "aspect_sentiment.csv",
        "agent_insights.csv",
        "metadata.json",
    ]
    return all((PROCESSED_DIR / name).exists() for name in required)
