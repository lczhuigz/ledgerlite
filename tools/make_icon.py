"""生成应用图标（assets/app.ico / assets/app.png）。

用法：``uv run python tools/make_icon.py``
不需要外部素材，纯代码绘制，改颜色改 MACRO 即可。
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"

CANVAS = 512
ACCENT = (47, 111, 237)  # #2f6fed，与界面主色一致
ACCENT_DEEP = (37, 89, 208)
WHITE = (255, 255, 255)
RADIUS = int(CANVAS * 0.23)

FONT_CANDIDATES = [
    (r"C:\Windows\Fonts\msyhbd.ttc", 0),
    (r"C:\Windows\Fonts\msyh.ttc", 0),
    (r"C:\Windows\Fonts\simhei.ttf", 0),
]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path, index in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size, index=index)
    return ImageFont.load_default()


def build_icon() -> Image.Image:
    base = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(base)
    # 竖向渐变底
    for y in range(CANVAS):
        ratio = y / CANVAS
        color = tuple(
            int(ACCENT[i] + (ACCENT_DEEP[i] - ACCENT[i]) * ratio) for i in range(3)
        )
        draw.line([(0, y), (CANVAS, y)], fill=(*color, 255))

    # 圆角遮罩
    mask = Image.new("L", (CANVAS, CANVAS), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, CANVAS - 1, CANVAS - 1], radius=RADIUS, fill=255
    )
    icon = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    icon.paste(base, (0, 0), mask)

    draw = ImageDraw.Draw(icon)
    # 人民币符号
    font = load_font(int(CANVAS * 0.58))
    symbol = "¥"
    box = draw.textbbox((0, 0), symbol, font=font)
    width = box[2] - box[0]
    height = box[3] - box[1]
    draw.text(
        ((CANVAS - width) / 2 - box[0], (CANVAS - height) / 2 - box[1] - CANVAS * 0.02),
        symbol,
        font=font,
        fill=WHITE,
    )

    # 底部两条短线，暗示账本条目
    line_w = int(CANVAS * 0.26)
    y = int(CANVAS * 0.78)
    for offset, alpha in ((0, 235), (int(CANVAS * 0.055), 140)):
        draw.rounded_rectangle(
            [(CANVAS - line_w) // 2, y + offset, (CANVAS + line_w) // 2, y + offset + int(CANVAS * 0.022)],
            radius=int(CANVAS * 0.011),
            fill=(*WHITE, alpha),
        )
    return icon


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    icon = build_icon()
    png_path = ASSETS / "app.png"
    ico_path = ASSETS / "app.ico"
    icon.resize((256, 256), Image.LANCZOS).save(png_path)
    icon.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"已生成 {png_path}")
    print(f"已生成 {ico_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
