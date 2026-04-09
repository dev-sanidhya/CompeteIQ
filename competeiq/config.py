from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"

BRANDS = ["Safari", "Skybags", "American Tourister", "VIP", "Aristocrat"]
DEFAULT_PRODUCTS_PER_BRAND = 10
DEFAULT_VISIBLE_REVIEWS_PER_PRODUCT = 6

SEARCH_URL_TEMPLATE = "https://www.amazon.in/s?k={query}"
TEXT_PROXY_PREFIX = "https://r.jina.ai/http://"
