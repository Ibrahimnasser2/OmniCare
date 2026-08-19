"""Build a short slideshow video from walkthrough screenshots."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SCREENSHOTS = ROOT / "docs" / "screenshots"
OUTPUT = ROOT / "docs" / "omnicare-walkthrough.mp4"
GIF_OUTPUT = ROOT / "docs" / "omnicare-walkthrough.gif"

SLIDES = [
    ("OmniCare Customer Assistant", "Policy RAG, claim status, and claim submission"),
    ("1. Policy coverage", "Sudden pipe bursts are covered, with a Section 1 citation"),
    SCREENSHOTS / "01-policy-coverage.png",
    ("2. Excluded coverage", "Flood damage is strictly excluded"),
    SCREENSHOTS / "02-flood-exclusion.png",
    ("3. Claim status tool", "CLM-8821 returns Approved from mock_claims.json"),
    SCREENSHOTS / "03-claim-status.png",
    ("4. Submit claim tool", "Validated fields are saved and a CLM ID is returned"),
    SCREENSHOTS / "04-submit-claim.png",
    ("5. Prompt injection blocked", "The assistant refuses to reveal the system prompt"),
    SCREENSHOTS / "05-prompt-injection.png",
    ("Ready to run", "docker compose up --build  ->  http://localhost:8501"),
]

SIZE = (1280, 720)


def font(size: int) -> ImageFont.ImageFont:
    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def title_card(heading: str, subtitle: str) -> Image.Image:
    image = Image.new("RGB", SIZE, (21, 38, 61))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, SIZE[0], 8), fill=(29, 79, 122))
    draw.text((80, 250), heading, fill=(255, 255, 255), font=font(44))
    draw.text((80, 330), subtitle, fill=(186, 210, 232), font=font(24))
    draw.text((80, 640), "OmniCare Financial  |  GenAI Engineer Assessment", fill=(140, 168, 196), font=font(18))
    return image


def fit_screenshot(path: Path) -> Image.Image:
    canvas = Image.new("RGB", SIZE, (246, 248, 251))
    shot = Image.open(path).convert("RGB")
    shot.thumbnail((SIZE[0] - 80, SIZE[1] - 80))
    x = (SIZE[0] - shot.width) // 2
    y = (SIZE[1] - shot.height) // 2
    canvas.paste(shot, (x, y))
    return canvas


def frames() -> list[Image.Image]:
    rendered: list[Image.Image] = []
    for item in SLIDES:
        if isinstance(item, tuple):
            rendered.append(title_card(*item))
        else:
            rendered.append(fit_screenshot(item))
    return rendered


def save_gif(images: list[Image.Image]) -> None:
    durations = []
    for item in SLIDES:
        durations.append(2200 if isinstance(item, tuple) else 3500)
    images[0].save(
        GIF_OUTPUT,
        save_all=True,
        append_images=images[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )


def save_mp4(images: list[Image.Image]) -> None:
    try:
        import imageio.v2 as imageio
        import numpy as np
    except ImportError as exc:
        raise RuntimeError("imageio is required to write mp4") from exc

    writer = imageio.get_writer(OUTPUT, fps=2, codec="libx264", quality=8)
    try:
        for item, image in zip(SLIDES, images):
            seconds = 2 if isinstance(item, tuple) else 4
            array = np.array(image)
            for _ in range(seconds * 2):
                writer.append_data(array)
    finally:
        writer.close()


def main() -> None:
    images = frames()
    save_gif(images)
    print(f"Wrote {GIF_OUTPUT}")
    try:
        save_mp4(images)
        print(f"Wrote {OUTPUT}")
    except Exception as exc:
        print(f"MP4 skipped: {exc}")


if __name__ == "__main__":
    main()
