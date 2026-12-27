"""
Generates a multi-size Windows .ico file (taskcrew.ico) for PyInstaller executable packaging.
Uses Pillow offline — no external assets required.
"""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


def generate_ico(output_path: Path = Path("taskcrew.ico")) -> Path:
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([12, 12, size - 12, size - 12], radius=56, fill=(37, 99, 235, 255))
    draw.rounded_rectangle([26, 26, size - 26, size - 26], radius=44, fill=(15, 23, 42, 70))
    draw.line([(72, 134), (110, 172), (186, 88)], fill=(255, 255, 255, 255), width=24, joint="curve")
    draw.ellipse([172, 162, 206, 196], fill=(16, 185, 129, 255))

    output_path = Path(output_path)
    img.save(
        output_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return output_path


if __name__ == "__main__":
    out = generate_ico(Path(__file__).resolve().parent / "taskcrew.ico")
    print(f"Generated icon: {out}")
