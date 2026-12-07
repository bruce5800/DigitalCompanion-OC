#!/usr/bin/env python3
"""Compose a non-destructive bilingual candidate from a native hug-study capture."""
import argparse
import shutil
from pathlib import Path

from PIL import Image
from generate_previews import compose_hero_banner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with Image.open(args.capture) as source:
        source = source.convert("RGBA")
        assert source.size == (3840, 2160)
        for language, headline, subtitle in [
            ("zh-Hans", "把可爱抱在怀里", "四位伙伴 · 原版与 Q 版形象展示"),
            ("en", "Four companions. A little more to love.", "Original companions, holding their chibi selves."),
        ]:
            directory = args.output / language
            directory.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.capture, directory / "01-hug-door-front-raw.png")
            compose_hero_banner(source, directory / "01-hug-door-front-candidate.png", headline, subtitle)


if __name__ == "__main__":
    main()
