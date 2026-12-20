"""A data-free ASTM D86 schematic with explicit, correctly labelled axes."""

import io
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def wants_distillation_schematic(prompt: str, reference: str = "") -> bool:
    text = f"{prompt}\n{reference}"
    if re.search(r"(?:عکس|تصویر)\s+(?:از\s+)?دستگاه|\b(?:photo|image) of (?:an? |the )?(?:apparatus|instrument)\b", prompt, re.I):
        return False
    if not re.search(r"\bd\s*[- ]?\s*86\b", text, re.I):
        return False
    if not re.search(r"تقطیر|distillation", text, re.I) or not re.search(r"نمودار|منحنی|chart|curve|graph", text, re.I):
        return False
    # Never substitute a generic illustration for user-provided test readings.
    return not bool(re.search(
        r"(?:\b(?:IBP|FBP|T\s*\d+)\s*[:=]\s*[-+]?\d|\d+\s*(?:°\s*[CF]|درجه)|\d+\s*%\s*[:=]\s*\d+)",
        text, re.I,
    ))


def render_distillation_schematic() -> bytes:
    font_dir = Path(__file__).parent / "fonts"

    def regular(size: int):
        return ImageFont.truetype(str(font_dir / "Vazir-Regular.ttf"), size)

    def bold(size: int):
        return ImageFont.truetype(str(font_dir / "Vazir-Bold.ttf"), size)

    image = Image.new("RGB", (1200, 800), "white")
    draw = ImageDraw.Draw(image)
    ink, muted, accent = "#172b42", "#526579", "#007f90"

    draw.text((600, 42), "ASTM D86 - Distillation curve", fill=ink, font=bold(40), anchor="mt")
    draw.text((600, 100), "Illustrative schematic - no measured sample data", fill=muted, font=regular(26), anchor="mt")
    left, top, right, bottom = 134, 200, 1100, 650
    draw.text((left, 151), "Distillation temperature (°C), corrected to 101.3 kPa", fill=ink, font=regular(24))

    def coordinate(percent: float) -> tuple[float, float]:
        fraction = percent / 100
        # A normalized illustrative curve, deliberately without temperature values.
        height = 0.12 + 0.78 * (0.65 * fraction + 0.35 * fraction ** 3)
        return left + fraction * (right - left), bottom - height * (bottom - top)

    for percent in (0, 10, 30, 50, 70, 90, 100):
        x, _ = coordinate(percent)
        draw.line((x, top, x, bottom), fill="#e2e8ef", width=2)
        draw.text((x, bottom + 12), str(percent), fill=ink, font=regular(24), anchor="mt")
    draw.line((left, top, left, bottom, right, bottom), fill=ink, width=4)
    draw.line([coordinate(percent) for percent in range(91)], fill=accent, width=7)
    for percent in (0, 10, 30, 50, 70, 90):
        x, y = coordinate(percent)
        draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill=accent, outline="white", width=2)
        draw.text((x + 25 if percent == 0 else x, y - 14), "IBP" if percent == 0 else f"T{percent}", fill=ink, font=bold(25), anchor="mb")

    draw.text((600, 699), "Volume recovered (%)", fill=ink, font=bold(27), anchor="mt")
    draw.text((600, 755), "Final boiling point (FBP) is reported separately; it is not fixed at 100% recovery.",
              fill=muted, font=regular(21), anchor="mt")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
