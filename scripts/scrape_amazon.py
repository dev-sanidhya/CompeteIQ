from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pandas as pd

from competeiq.config import BRANDS, INTERIM_DIR
from competeiq.scraper import scrape_all_brands


def main() -> None:
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    products, reviews, aspect_mentions = scrape_all_brands(BRANDS)
    pd.DataFrame(products).to_csv(INTERIM_DIR / "products_raw.csv", index=False)
    pd.DataFrame(reviews).to_csv(INTERIM_DIR / "reviews_raw.csv", index=False)
    pd.DataFrame(aspect_mentions).to_csv(INTERIM_DIR / "aspect_mentions_raw.csv", index=False)
    print(
        f"Scraped {len(products)} products and {len(reviews)} visible reviews "
        f"across {len(BRANDS)} brands."
    )


if __name__ == "__main__":
    main()
