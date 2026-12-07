#!/usr/bin/env python3
"""Compose App Store-ready screenshots from deterministic simulator captures."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parent
PHONE_DIR = ROOT / "zh-Hans" / "iPhone"
VISION_DIR = ROOT / "zh-Hans" / "VisionPro"
ICON_PATH = ROOT.parent / "DigitalCompanionPhone" / "Assets.xcassets" / "AppIcon.appiconset" / "AppIcon1024.png"
FONT_PATH = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    # TTC index 1 is the heavier face on current macOS; fall back gracefully.
    try:
        return ImageFont.truetype(FONT_PATH, size=size, index=1 if bold else 0)
    except OSError:
        return ImageFont.truetype("/System/Library/Fonts/STHeiti Medium.ttc", size=size)


def vertical_gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    width, height = size
    image = Image.new("RGB", size)
    pixels = image.load()
    for y in range(height):
        t = y / max(height - 1, 1)
        color = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom))
        for x in range(width):
            pixels[x, y] = color
    return image


def rounded_icon(size: int) -> Image.Image:
    icon = Image.open(ICON_PATH).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size, size), radius=round(size * 0.23), fill=255)
    icon.putalpha(mask)
    return icon


def rounded_card(source: Image.Image, size: tuple[int, int], radius: int) -> Image.Image:
    fitted = source.convert("RGB").resize(size, Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0], size[1]), radius=radius, fill=255)
    fitted.putalpha(mask)
    return fitted


def draw_brand(draw: ImageDraw.ImageDraw, canvas: Image.Image, x: int, y: int, icon_size: int, text_color: tuple[int, int, int], name: str):
    canvas.alpha_composite(rounded_icon(icon_size), (x, y))
    draw.text((x + icon_size + 24, y + icon_size // 2), name, font=font(round(icon_size * 0.38), True), fill=text_color, anchor="lm")


def compose_phone(source_name: str, output_name: str, headline: str, subtitle: str,
                  directory: Path = PHONE_DIR, brand: str = "炉边·随身"):
    width, height = 1320, 2868
    canvas = vertical_gradient((width, height), (255, 246, 235), (247, 169, 170)).convert("RGBA")
    draw = ImageDraw.Draw(canvas)
    ink = (91, 49, 44)
    draw_brand(draw, canvas, 88, 74, 92, ink, brand)
    draw.multiline_text((88, 224), headline, font=font(78, True), fill=ink, spacing=12)
    draw.text((90, 424), subtitle, font=font(34), fill=(126, 79, 72))

    source = Image.open(directory / source_name)
    card_width = 1030
    card_size = (card_width, round(source.height * card_width / source.width))
    x, y = (width - card_width) // 2, 535
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_draw.rounded_rectangle((x, y + 18, x + card_size[0], y + card_size[1] + 18), radius=72, fill=(103, 52, 47, 60))
    shadow = shadow.filter(ImageFilter.GaussianBlur(28))
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(rounded_card(source, card_size, 68), (x, y))
    finished = canvas.convert("RGB")
    finished.save(directory / output_name, quality=96)

    # App Store Connect's current default iPhone slot is the 6.3-inch display.
    medium_dir = directory.parent / "iPhone-6.3"
    medium_dir.mkdir(parents=True, exist_ok=True)
    finished.resize((1206, 2622), Image.Resampling.LANCZOS).save(
        medium_dir / output_name, quality=96
    )


def compose_hero_banner(source: Image.Image, output: Path, headline: str, subtitle: str,
                        brand: str = "炉边"):
    """A compact hero header whose title is centered on the full image, not the logo."""
    canvas = source.convert("RGBA").copy()
    panel = Image.new("RGBA", canvas.size)
    ImageDraw.Draw(panel).rounded_rectangle(
        (100, 40, 3740, 240), radius=44,
        fill=(255, 242, 226, 240), outline=(255, 255, 255, 180), width=3,
    )
    canvas.alpha_composite(panel)
    canvas.alpha_composite(rounded_icon(80), (150, 90))
    draw = ImageDraw.Draw(canvas)
    ink = (91, 49, 44)
    draw.text((265, 130), brand, font=font(40, True), fill=ink, anchor="lm")
    draw.text((1920, 108), headline, font=font(84 if len(headline) < 25 else 76, True), fill=ink, anchor="mm")
    draw.text((1920, 190), subtitle, font=font(34), fill=(126, 79, 72), anchor="mm")
    canvas.convert("RGB").save(output)


def compose_vision(source_name: str, output_name: str, headline: str, subtitle: str,
                   directory: Path = VISION_DIR, brand: str = "炉边"):
    source = Image.open(directory / source_name).convert("RGBA")
    if source.size != (3840, 2160):
        raise ValueError(f"Expected a native 3840×2160 Vision Pro capture: {source_name}")
    hero = source_name == "01-hero-raw.png"
    if hero:
        compose_hero_banner(source, directory / output_name, headline, subtitle, brand)
        return
    workshop = source_name == "06-avatar-studio-raw.png"
    pair = source_name in {
        "02-immersive-kemei-raw.png", "03-immersive-xiaochai-raw.png",
        "04-immersive-shenmei-raw.png", "08-immersive-jinmei-raw.png",
    }
    # Keep the native framing: all four original/chibi pairs must remain visible.
    canvas = source.copy()

    # Pair portraits occupy the left/center; keep their captions in the empty
    # upper-right. Feature captures retain their original left-hand captions.
    if workshop:
        left, top, right, bottom = 145, 124, 1330, 670
        logo, heading, sub = 90, 80, 36
    elif pair:
        left, top, right, bottom = 2260, 124, 3700, 670
        logo, heading, sub = 90, 80, 36
    else:
        left, top, right, bottom = 145, 124, 1490, 670
        logo, heading, sub = 90, 80, 36

    panel = Image.new("RGBA", source.size, (0, 0, 0, 0))
    ink = (91, 49, 44)
    ImageDraw.Draw(panel).rounded_rectangle(
        (left, top, right, bottom), radius=62,
        fill=(255, 242, 226, 235), outline=(255, 255, 255, 165), width=3
    )
    shadow = Image.new("RGBA", source.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (left, top + 18, right, bottom + 18), radius=62, fill=(71, 40, 37, 65)
    )
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(30)))
    canvas.alpha_composite(panel)

    draw = ImageDraw.Draw(canvas)
    x = left + 62
    draw_brand(draw, canvas, x, top + 54, logo, ink, brand)
    draw.multiline_text((x, top + 180), headline, font=font(heading, True), fill=ink, spacing=10)
    draw.text((x, bottom - 96), subtitle, font=font(sub), fill=(126, 79, 72))
    canvas.convert("RGB").save(directory / output_name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=ROOT, help="root containing the captured locale folders")
    parser.add_argument("--platform", choices=["all", "vision", "iphone"], default="all")
    args = parser.parse_args()
    root = args.directory
    phone_specs = [
        ("01-chat-raw.png", "01-listens.png", "随时有人，\n认真听你说", "从一句“今天有点累”开始。"),
        ("02-chat-kemei-raw.png", "02-thinks-with-you.png", "不只回应，\n也陪你理清思绪", "把压力拆小一点，把下一步看清一点。"),
        ("03-chat-xiaochai-raw.png", "03-small-joys.png", "把平凡日子，\n聊成小期待", "不同性格，陪你度过不同心情。"),
        ("04-profile-raw.png", "04-your-avatar.png", "选择属于你的样子", "原创头像，让每一次对话更像你。"),
        ("05-memory-raw.png", "05-remembers.png", "越聊越懂你", "记住你的偏好，也珍藏共同经历。"),
    ]
    for spec in phone_specs:
        if args.platform != "vision":
            compose_phone(*spec, directory=root / "zh-Hans" / "iPhone")

    vision_specs = [
        ("01-hero-raw.png", "01-spatial-chat.png", "把可爱抱在怀里", "四位伙伴 · 原版与 Q 版形象展示"),
        ("02-immersive-kemei-raw.png", "02-companion-kemei.png", "克妹，\n陪你慢慢理清", "先看清最重要的那一件事。"),
        ("03-immersive-xiaochai-raw.png", "03-companion-xiaochai.png", "小柴，\n多想一步", "关心藏在不起眼的小细节里。"),
        ("04-immersive-shenmei-raw.png", "04-companion-shenmei.png", "一点日常，\n也能聊得有趣", "活泼的深妹，也愿意安静地听。"),
        ("05-gesture-guide-raw.png", "05-gesture-interaction.png", "挥挥手，\n她就会回应", "握拳说话、挥手招呼，用手势自然互动。"),
        ("06-avatar-studio-raw.png", "06-character-workshop.png", "在角色工坊，\n设计她的样子", "发型、服饰、发色与声线，由你选择。"),
        ("07-movement-mode-raw.png", "07-movement-modes.png", "静止、跟随、\n自主切换", "选择此刻适合的角色行动方式。"),
        ("08-immersive-jinmei-raw.png", "08-companion-jinmei.png", "金妹，\n两种模样的陪伴", "原版与 Q 版，都是熟悉的她。"),
    ]
    for spec in vision_specs:
        if args.platform != "iphone":
            compose_vision(*spec, directory=root / "zh-Hans" / "VisionPro")

    english_phone_specs = [
        ("01-chat-raw.png", "01-listens.png", "Someone to listen,\nanytime", "Start with: Today was a long day."),
        ("02-chat-kemei-raw.png", "02-thinks-with-you.png", "Make sense of\nwhat matters", "Small steps make tomorrow feel clearer."),
        ("03-chat-xiaochai-raw.png", "03-small-joys.png", "Find joy in the\neveryday", "Different personalities for different moods."),
        ("04-profile-raw.png", "04-your-avatar.png", "Make it feel\nmore like you", "Choose an original avatar and share your story."),
        ("05-memory-raw.png", "05-remembers.png", "A companion who\nremembers", "Preferences and shared moments stay with you."),
    ]
    for spec in english_phone_specs:
        if args.platform != "vision":
            compose_phone(*spec, directory=root / "en" / "iPhone", brand="炉边·随身")

    english_vision_specs = [
        ("01-hero-raw.png", "01-spatial-chat.png", "Four companions. A little more to love.", "Original companions, holding their chibi selves."),
        ("02-immersive-kemei-raw.png", "02-companion-kemei.png", "Take it one\nstep at a time", "Kemei helps you find what matters."),
        ("03-immersive-xiaochai-raw.png", "03-companion-xiaochai.png", "The little things\nmatter", "Xiaochai thinks one step ahead."),
        ("04-immersive-shenmei-raw.png", "04-companion-shenmei.png", "A little joy in\nan ordinary day", "Trade a small story with Shenmei."),
        ("05-gesture-guide-raw.png", "05-gesture-interaction.png", "Say hello\nwith a wave", "Speak, wave, and connect with hand gestures."),
        ("06-avatar-studio-raw.png", "06-character-workshop.png", "Make your\ncompanion yours", "Choose her style, hair, colors, and voice."),
        ("07-movement-mode-raw.png", "07-movement-modes.png", "Stay, follow,\nor explore", "Choose how your companion moves with you."),
        ("08-immersive-jinmei-raw.png", "08-companion-jinmei.png", "Meet Jinmei,\nbig and small", "Original or chibi. The same familiar companion."),
    ]
    for spec in english_vision_specs:
        if args.platform != "iphone":
            compose_vision(*spec, directory=root / "en" / "VisionPro", brand="炉边")


if __name__ == "__main__":
    main()
