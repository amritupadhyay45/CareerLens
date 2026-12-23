"""Builds docs/screenshots/demo.gif from the screenshots (run `npm run screenshots` first).

This is a slideshow of real screenshots, not a screen recording. Replace it with a recording
of your own if you want to show the app being used.

    backend/venv/bin/python e2e/tools/make_demo_gif.py
"""

from pathlib import Path

from PIL import Image

SHOTS = Path(__file__).resolve().parents[2] / "docs" / "screenshots"
FRAMES = [
    ("dashboard-light.png", 2200),
    ("analysis-light.png", 2200),
    ("resume-quality-light.png", 2000),
    ("applications-light.png", 2000),
    ("optimizer-light.png", 2600),
    ("dashboard-dark.png", 2200),
]
WIDTH = 960


def main() -> None:
    images = []
    for name, _ in FRAMES:
        image = Image.open(SHOTS / name).convert("RGB")
        height = round(image.height * WIDTH / image.width)
        images.append(image.resize((WIDTH, height), Image.LANCZOS))
    # One shared adaptive palette keeps colours stable between frames and the file small.
    palette_source = Image.new("RGB", (WIDTH, images[0].height * len(images)))
    for index, image in enumerate(images):
        palette_source.paste(image, (0, index * images[0].height))
    palette = palette_source.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    frames = [image.quantize(palette=palette, dither=Image.Dither.NONE) for image in images]
    out = SHOTS / "demo.gif"
    frames[0].save(
        out,
        save_all=True,
        append_images=frames[1:],
        duration=[ms for _, ms in FRAMES],
        loop=0,
        optimize=True,
    )
    print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB, {len(frames)} frames)")


if __name__ == "__main__":
    main()
