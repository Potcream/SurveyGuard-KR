"""Independent seed block. Run from benchmark/local."""
import argparse
from pathlib import Path

from analyze import export
from run import run

DIRECTORY = Path("repeat")
OFFSET = 970300


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", action="store_true",
                        help="Run all models in an empty repeat folder before scoring")
    args = parser.parse_args()
    if args.capture:
        DIRECTORY.mkdir(exist_ok=True)
        if any(DIRECTORY.glob("*.jsonl")):
            parser.error("Keep archived results intact. Use a fresh empty repeat folder.")
        for group in (1, 2, 3):
            run(group, DIRECTORY, OFFSET)
    export(DIRECTORY, OFFSET)


if __name__ == "__main__":
    main()
