"""Run native OCR in a child Python process so it can be stopped on timeout."""

import sys
from pathlib import Path

from PIL import Image
from tesserocr import PSM, PyTessBaseAPI


def main():
    data_dir = Path(__file__).with_name("ocr_data")
    with Image.open(sys.stdin.buffer, formats=("PNG",)) as image:
        pixels = image.tobytes()
        with PyTessBaseAPI(path=str(data_dir), lang="por+eng", psm=PSM.AUTO) as engine:
            engine.SetImageBytes(pixels, image.width, image.height, 1, image.width)
            sys.stdout.buffer.write(engine.GetUTF8Text().encode("utf-8"))


if __name__ == "__main__":
    main()
