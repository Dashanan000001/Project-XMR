"""Validate and copy a private configuration without overwriting existing files."""

import argparse
from pathlib import Path

from config.settings import load


def copy_config(source, destination):
    config = load(source)
    with destination.open("x", encoding="utf-8") as output:
        output.write(config.model_dump_json(indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    copy_config(args.source, args.destination)
