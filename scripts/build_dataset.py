from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from competeiq.config import RAW_DIR, INTERIM_DIR, PROCESSED_DIR


def main() -> None:
    for directory in (RAW_DIR, INTERIM_DIR, PROCESSED_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    print("Data directories are ready.")


if __name__ == "__main__":
    main()
