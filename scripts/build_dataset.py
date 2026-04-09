from pathlib import Path
import sys

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from competeiq.analytics import build_analytics, write_analytics
from competeiq.config import RAW_DIR, INTERIM_DIR, PROCESSED_DIR
from competeiq.scraper import scrape_all_brands


def main() -> None:
    for directory in (RAW_DIR, INTERIM_DIR, PROCESSED_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    products_path = INTERIM_DIR / "products_raw.csv"
    reviews_path = INTERIM_DIR / "reviews_raw.csv"
    aspects_path = INTERIM_DIR / "aspect_mentions_raw.csv"

    if products_path.exists() and reviews_path.exists() and aspects_path.exists():
        products_df = pd.read_csv(products_path)
        reviews_df = pd.read_csv(reviews_path)
        aspect_mentions_df = pd.read_csv(aspects_path)
    else:
        products, reviews, aspect_mentions = scrape_all_brands()
        products_df = pd.DataFrame(products)
        reviews_df = pd.DataFrame(reviews)
        aspect_mentions_df = pd.DataFrame(aspect_mentions)
        products_df.to_csv(products_path, index=False)
        reviews_df.to_csv(reviews_path, index=False)
        aspect_mentions_df.to_csv(aspects_path, index=False)

    outputs = build_analytics(
        products_df,
        reviews_df,
        aspect_mentions_df,
    )
    write_analytics(outputs)
    print(
        f"Built dataset with {len(products_df)} products, "
        f"{len(reviews_df)} visible reviews, and {len(aspect_mentions_df)} aspect mention rows."
    )


if __name__ == "__main__":
    main()
