from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from competeiq.config import BRANDS


def main() -> None:
    print("Scraper placeholder. Brands:", ", ".join(BRANDS))


if __name__ == "__main__":
    main()
