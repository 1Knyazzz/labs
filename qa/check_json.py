import json
import sys
from pathlib import Path


def main():
    for path in map(Path, sys.argv[1:]):
        with path.open(encoding="utf-8") as file:
            json.load(file)


if __name__ == "__main__":
    main()
