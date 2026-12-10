"""
CLI utility to test Gemini Vision extraction on local flyer images without hitting Apify.

Usage:
    GEMINI_API_KEY=... python -m app.scripts.test_flyer_extract ../samples/simoni_p1.png ../samples/simoni_p2.png
"""

import sys
from pathlib import Path

from app.services.extraction.gemini_extractor import GeminiFlyerExtractor


def main() -> None:
    if len(sys.argv) < 2:
        print("Uso: python -m app.scripts.test_flyer_extract <imagem1> [imagem2 ...]")
        sys.exit(1)

    pages: list[tuple[int, bytes, str]] = []
    for idx, path_str in enumerate(sys.argv[1:], start=1):
        p = Path(path_str)
        mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
        pages.append((idx, p.read_bytes(), mime))

    extractor = GeminiFlyerExtractor()
    result = extractor.extract_flyer_batch(pages=pages)
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
