#!/usr/bin/env python3
"""Render an exact PNG summary image from Costco purchase analysis JSON."""

from __future__ import annotations

import base64
import io
import json
import os
import re
import sys
from textwrap import wrap
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageFont


W, H = 1536, 1024
MARGIN = 52
CARD = "#ffffff"
INK = "#071225"
MUTED = "#445064"
SUBTLE = "#6b7280"
LINE = "#dce3ec"
GREEN = "#08752f"
GREEN_BG = "#f1fbf2"
RED = "#b3261e"
RED_BG = "#fff0ef"
BLUE = "#0f5bd7"
BLUE_2 = "#2478ef"
BLUE_BG = "#eaf3ff"
PAGE = "#fbfdff"


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size, index=1 if bold and path.endswith(".ttc") else 0)
            except Exception:
                continue
    return ImageFont.load_default()


def load_emoji_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "/System/Library/Fonts/Apple Color Emoji.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return load_font(size, True)


FONT_TITLE = load_font(58, True)
FONT_H2 = load_font(29, True)
FONT_H3 = load_font(22, True)
FONT_BODY = load_font(18)
FONT_SMALL = load_font(15)
FONT_TINY = load_font(13)
FONT_NUM = load_font(31, True)
FONT_EMOJI = load_emoji_font(64)


def rounded(draw: ImageDraw.ImageDraw, box, fill, outline=LINE, radius=14, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def text(draw: ImageDraw.ImageDraw, xy, value, font=FONT_BODY, fill=INK, max_chars=None, line_gap=5):
    x, y = xy
    lines = [str(value)]
    if max_chars:
        lines = []
        for part in str(value).splitlines() or [""]:
            lines.extend(wrap(part, width=max_chars) or [""])
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + line_gap
    return y


def center_text(draw: ImageDraw.ImageDraw, box, value, font, fill=INK):
    bbox = draw.textbbox((0, 0), str(value), font=font)
    x = box[0] + (box[2] - box[0] - (bbox[2] - bbox[0])) / 2
    y = box[1] + (box[3] - box[1] - (bbox[3] - bbox[1])) / 2
    draw.text((x, y), str(value), font=font, fill=fill)


def fit_line(value: str, max_chars: int) -> str:
    value = " ".join(str(value).split())
    return value if len(value) <= max_chars else value[: max(0, max_chars - 1)].rstrip() + "..."


def fit_text_width(draw: ImageDraw.ImageDraw, value: str, font, max_width: int) -> str:
    value = " ".join(str(value).split())
    if draw.textbbox((0, 0), value, font=font)[2] <= max_width:
        return value
    while len(value) > 4 and draw.textbbox((0, 0), value + "...", font=font)[2] > max_width:
        value = value[:-1].rstrip()
    return value + "..."


def paste_emoji(image: Image.Image, xy, value: str, target_size: int = 36):
    canvas = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    canvas_draw = ImageDraw.Draw(canvas)
    try:
        canvas_draw.text((0, 0), value, font=FONT_EMOJI, embedded_color=True)
    except TypeError:
        canvas_draw.text((0, 0), value, font=FONT_EMOJI, fill=INK)
    alpha_box = canvas.getchannel("A").getbbox()
    if not alpha_box:
        return
    cropped = canvas.crop(alpha_box)
    cropped.thumbnail((target_size, target_size), Image.Resampling.LANCZOS)
    image.alpha_composite(cropped, (int(xy[0]), int(xy[1])))


def draw_icon(draw: ImageDraw.ImageDraw, x: int, y: int, kind: str, color=BLUE):
    if kind == "money":
        draw.ellipse((x + 14, y + 14, x + 74, y + 74), outline=color, width=5)
        center_text(draw, (x + 14, y + 13, x + 74, y + 74), "$", load_font(42, True), color)
    elif kind == "receipt":
        draw.rounded_rectangle((x + 20, y + 14, x + 68, y + 78), radius=5, outline=color, width=5)
        for yy in [30, 44, 58]:
            draw.line((x + 30, y + yy, x + 58, y + yy), fill=color, width=4)
    elif kind == "cube":
        draw.polygon([(x + 44, y + 14), (x + 76, y + 32), (x + 44, y + 50), (x + 12, y + 32)], fill=color)
        draw.polygon([(x + 12, y + 36), (x + 44, y + 54), (x + 44, y + 84), (x + 12, y + 66)], fill="#2f7cf0")
        draw.polygon([(x + 76, y + 36), (x + 44, y + 54), (x + 44, y + 84), (x + 76, y + 66)], fill="#0b4fbf")
    elif kind == "calendar":
        draw.rounded_rectangle((x + 16, y + 18, x + 72, y + 74), radius=5, outline=color, width=5)
        draw.line((x + 16, y + 34, x + 72, y + 34), fill=color, width=5)
        for px in [30, 46, 62]:
            for py in [48, 62]:
                draw.rectangle((x + px - 3, y + py - 3, x + px + 3, y + py + 3), fill=color)


def metric(draw, x, y, w, h, label, value, icon_kind):
    rounded(draw, (x, y, x + w, y + h), CARD, radius=14)
    rounded(draw, (x + 24, y + 28, x + 112, y + 116), BLUE_BG, outline=BLUE_BG, radius=20)
    draw_icon(draw, x + 24, y + 28, icon_kind)
    draw.text((x + 136, y + 38), str(label), font=FONT_H3, fill=INK)
    font = FONT_H3 if icon_kind == "calendar" else (FONT_NUM if len(str(value)) <= 24 else FONT_H2)
    draw.text((x + 136, y + 78), str(value), font=font, fill=BLUE)


def parse_amount(value) -> float:
    match = re.search(r"-?\d+(?:\.\d+)?", str(value or "").replace(",", ""))
    return float(match.group(0)) if match else 0.0


def draw_title(draw, title):
    bbox = draw.textbbox((0, 0), title, font=FONT_TITLE)
    tw = bbox[2] - bbox[0]
    tx = (W - tw) // 2
    ty = 24
    draw.text((tx, ty), title, font=FONT_TITLE, fill=INK)
    cy = ty + 30
    draw.line((tx - 160, cy, tx - 40, cy), fill=BLUE_2, width=2)
    draw.ellipse((tx - 172, cy - 6, tx - 160, cy + 6), fill=BLUE_2)
    draw.line((tx + tw + 40, cy, tx + tw + 160, cy), fill=BLUE_2, width=2)
    draw.ellipse((tx + tw + 160, cy - 6, tx + tw + 172, cy + 6), fill=BLUE_2)


def draw_member_card_icon(draw, x, y, accent):
    rounded(draw, (x, y, x + 150, y + 108), "#ffffff", outline="#cfd8e3", radius=11, width=2)
    draw.rectangle((x, y, x + 150, y + 7), fill="#005dab")
    draw.rectangle((x, y + 88, x + 150, y + 108), fill="#111827")
    draw.text((x + 14, y + 18), "COSTCO", font=load_font(25, True), fill="#e31837")
    draw.line((x + 16, y + 46, x + 84, y + 46), fill="#005dab", width=3)
    draw.line((x + 16, y + 53, x + 84, y + 53), fill="#005dab", width=3)
    draw.text((x + 15, y + 60), "WHOLESALE", font=FONT_TINY, fill="#005dab")
    rounded(draw, (x + 106, y + 26, x + 134, y + 48), "#d6a936", outline="#b78a2b", radius=4, width=1)
    draw.text((x + 28, y + 91), "EXECUTIVE MEMBER", font=FONT_TINY, fill="#f3d47a")


def draw_membership(image, draw, analysis, y=272):
    labels = analysis.get("labels", {})
    member = analysis.get("membership_value", {})
    visual = member.get("visual") or {}
    x, w, h = MARGIN, W - MARGIN * 2, 238
    tone = visual.get("tone", "red")
    accent = GREEN if tone == "green" else RED
    fill = GREEN_BG if tone == "green" else RED_BG
    rounded(draw, (x, y, x + w, y + h), fill, outline=accent, radius=14)
    draw_member_card_icon(draw, x + 54, y + 58, accent)
    draw.text((x + 214, y + 32), member.get("title") or labels.get("membership_value", "Costco 会员价值判断"), font=FONT_H2, fill=accent)

    metric_rows = member.get("display_metrics") or [
        {"label": labels.get("year", "年份"), "value": member.get("year", "")},
        {"label": labels.get("membership_plan", "会员类型"), "value": member.get("membership_plan_display") or member.get("membership_plan", "")},
        {"label": labels.get("membership_cost", "会员费"), "value": member.get("membership_cost", "")},
        {"label": labels.get("member_savings", "已识别会员优惠"), "value": member.get("member_savings_identified", "")},
        {"label": labels.get("executive_reward", "Executive 2% reward"), "value": member.get("executive_reward_estimate", "")},
        {"label": labels.get("net_value", "净值"), "value": member.get("net_value", "")},
    ]
    cols = [(item.get("label", ""), item.get("value", "")) for item in metric_rows]
    start_x = x + 214
    result_x = x + w - 286
    metrics_width = result_x - 42 - start_x
    if len(cols) == 5:
        col_widths = [242, 126, 142, 142, 116]
    else:
        base_width = max(86, metrics_width // max(1, len(cols)))
        col_widths = [base_width] * len(cols)
    cx = start_x
    for index, (k, v) in enumerate(cols):
        if index:
            draw.line((cx - 16, y + 86, cx - 16, y + 132), fill="#b6d6c2", width=1)
        draw.text((cx, y + 86), str(k), font=FONT_SMALL, fill=INK)
        value = str(v)
        if index == 0 and (" 至 " in value or " to " in value):
            splitter = " 至 " if " 至 " in value else " to "
            first, second = value.split(splitter, 1)
            connector = "至" if splitter.strip() == "至" else "to"
            draw.text((cx, y + 120), f"{first} {connector}", font=FONT_SMALL, fill=accent)
            draw.text((cx, y + 142), second, font=FONT_SMALL, fill=accent)
        else:
            font = FONT_BODY
            available = max(72, col_widths[index] - 10)
            if draw.textbbox((0, 0), value, font=font)[2] > available:
                font = FONT_SMALL
            while draw.textbbox((0, 0), value, font=font)[2] > available and len(value) > 4:
                value = value[:-2].rstrip() + "..."
            draw.text((cx, y + 124), value, font=font, fill=accent)
        cx += col_widths[index]

    draw.line((result_x - 26, y + 36, result_x - 26, y + h - 62), fill="#b6d6c2", width=1)
    draw.text((result_x, y + 42), "结论" if analysis.get("language") != "en" else "Conclusion", font=FONT_H3, fill=INK)
    rounded(draw, (result_x, y + 88, result_x + 260, y + 176), "#ffffff", outline=accent, radius=12, width=2)
    paste_emoji(image, (result_x + 22, y + 110), visual.get("emoji", "😭"), target_size=42)
    draw.text((result_x + 80, y + 118), fit_line(visual.get("label", ""), 12), font=FONT_H2, fill=accent)


def load_raster_product_image(source: str):
    raw = source or ""
    try:
        if raw.startswith("data:image/") and ";base64," in raw and "svg" not in raw[:40]:
            encoded = raw.split(";base64,", 1)[1]
            return Image.open(io.BytesIO(base64.b64decode(encoded))).convert("RGBA")
        if re.match(r"^https?://", raw, re.IGNORECASE):
            request = Request(raw, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(request, timeout=8) as response:
                payload = response.read(5_000_000)
            return Image.open(io.BytesIO(payload)).convert("RGBA")
        if raw and os.path.exists(raw):
            return Image.open(raw).convert("RGBA")
    except Exception:
        return None
    return None


def draw_product_thumbnail(image, draw, x, y, w, h, item):
    rounded(draw, (x, y, x + w, y + h), BLUE_BG, outline="#dbeafe", radius=10)
    loaded = load_raster_product_image(item.get("product_image", ""))
    if loaded:
        paste_cover(image, loaded, x + 4, y + 4, w - 8, h - 8)
        return
    draw_missing_thumbnail(draw, x, y, w, h)


def paste_cover(canvas, source, x, y, w, h):
    scale = max(w / source.width, h / source.height)
    resized = source.resize((max(1, int(source.width * scale)), max(1, int(source.height * scale))), Image.Resampling.LANCZOS)
    left = max(0, (resized.width - w) // 2)
    top = max(0, (resized.height - h) // 2)
    cropped = resized.crop((left, top, left + w, top + h))
    canvas.alpha_composite(cropped, (x, y))


def draw_missing_thumbnail(draw, x, y, w, h):
    rounded(draw, (x, y, x + w, y + h), "#f3f6fa", outline="#d9e1ea", radius=10)
    draw.rounded_rectangle((x + 28, y + 18, x + w - 28, y + h - 22), radius=6, outline=SUBTLE, width=3)
    draw.ellipse((x + 37, y + 26, x + 47, y + 36), fill=SUBTLE)
    draw.line((x + 31, y + h - 28, x + 48, y + h - 42, x + 66, y + h - 28), fill=SUBTLE, width=3)


def draw_day_thumbnail(image, draw, x, y, w, h, item):
    photos = item.get("representative_images") or []
    loaded = [load_raster_product_image(photo.get("product_image", "")) for photo in photos[:4]]
    loaded = [photo for photo in loaded if photo is not None]
    if loaded:
        rounded(draw, (x, y, x + w, y + h), "#ffffff", outline="#dbeafe", radius=10)
        cells = [(x + 4, y + 4), (x + w // 2 + 2, y + 4), (x + 4, y + h // 2 + 2), (x + w // 2 + 2, y + h // 2 + 2)]
        cell_w = w // 2 - 6
        cell_h = h // 2 - 6
        for loaded_image, (cx, cy) in zip(loaded, cells):
            paste_cover(image, loaded_image, cx, cy, cell_w, cell_h)
        return
    rounded(draw, (x, y, x + w, y + h), BLUE_BG, outline="#dbeafe", radius=10)
    draw_icon(draw, x + 6, y + 2, "calendar", BLUE)


def draw_generated_thumbnail(draw, x, y, w, h, item):
    category = item.get("category_key", "")
    accent = {
        "Warehouse Visit": BLUE,
        "Automotive": "#344054",
        "Grocery": "#267a39",
        "Household Essentials": BLUE,
        "Electronics & Appliances": BLUE,
        "Health & Personal Care": "#b64b3c",
        "Home & Furniture": "#2d65b3",
    }.get(category, BLUE)
    draw.ellipse((x + w - 29, y + 7, x + w - 7, y + 29), fill="#ffffff")
    if category == "Warehouse Visit":
        draw.rectangle((x + 18, y + 20, x + w - 18, y + 54), fill="#ffffff", outline=accent, width=3)
        for yy in [29, 40, 51]:
            draw.line((x + 24, y + yy, x + w - 24, y + yy), fill=accent, width=3)
        for xx in [x + 38, x + 58, x + 76]:
            draw.line((xx, y + 20, xx, y + 54), fill=accent, width=2)
        draw.line((x + 28, y + 61, x + 66, y + 61, x + 60, y + 70, x + 34, y + 70, x + 28, y + 61), fill=accent, width=3)
        draw.ellipse((x + 37, y + 68, x + 45, y + 76), fill=accent)
        draw.ellipse((x + 55, y + 68, x + 63, y + 76), fill=accent)
    elif category == "Automotive":
        draw.arc((x + 20, y + 26, x + w - 20, y + 82), 200, 340, fill=accent, width=5)
        draw.ellipse((x + 27, y + 48, x + 51, y + 72), outline=accent, width=5)
        draw.ellipse((x + w - 51, y + 48, x + w - 27, y + 72), outline=accent, width=5)
    elif category == "Grocery":
        draw.polygon([(x + 25, y + 28), (x + w - 24, y + 28), (x + w - 32, y + 72), (x + 33, y + 72)], fill="#ffffff", outline=accent)
        draw.line((x + 36, y + 40, x + w - 36, y + 40), fill=accent, width=4)
        draw.line((x + 41, y + 54, x + w - 41, y + 54), fill=accent, width=4)
    elif category == "Household Essentials":
        draw.rounded_rectangle((x + 31, y + 18, x + w - 31, y + 72), radius=7, fill="#ffffff", outline=accent, width=4)
        for yy in [34, 48, 62]:
            draw.line((x + 43, y + yy, x + w - 43, y + yy), fill=accent, width=4)
    elif category == "Electronics & Appliances":
        draw.rounded_rectangle((x + 19, y + 20, x + w - 19, y + 58), radius=6, fill="#ffffff", outline=accent, width=4)
        draw.polygon([(x + 43, y + 62), (x + w - 43, y + 62), (x + w - 34, y + 74), (x + 34, y + 74)], fill="#ffffff", outline=accent)
    elif category == "Health & Personal Care":
        draw.rounded_rectangle((x + 32, y + 17, x + w - 32, y + 74), radius=10, fill="#ffffff", outline=accent, width=4)
        draw.line((x + 46, y + 46, x + w - 46, y + 46), fill=accent, width=5)
        draw.line((x + w // 2, y + 32, x + w // 2, y + 60), fill=accent, width=5)
    else:
        draw.rounded_rectangle((x + 24, y + 22, x + w - 24, y + 70), radius=9, fill="#ffffff", outline=accent, width=4)
        draw.line((x + 24, y + 43, x + w - 24, y + 43), fill=accent, width=3)


def draw_section_title(draw, x, y, icon_kind, title, color=BLUE):
    if icon_kind == "trophy":
        draw.polygon([(x + 12, y + 4), (x + 40, y + 4), (x + 36, y + 24), (x + 16, y + 24)], fill=color)
        draw.rectangle((x + 24, y + 24, x + 28, y + 38), fill=color)
        draw.rectangle((x + 16, y + 38, x + 36, y + 42), fill=color)
    elif icon_kind == "chart":
        draw.line((x + 8, y + 38, x + 44, y + 38), fill=color, width=4)
        draw.line((x + 10, y + 32, x + 22, y + 20, x + 32, y + 26, x + 44, y + 10), fill=color, width=4)
    elif icon_kind == "repeat":
        draw.arc((x + 8, y + 8, x + 42, y + 34), 185, 20, fill=color, width=4)
        draw.polygon([(x + 42, y + 12), (x + 48, y + 26), (x + 33, y + 24)], fill=color)
        draw.arc((x + 6, y + 14, x + 40, y + 42), 5, 200, fill=color, width=4)
        draw.polygon([(x + 6, y + 30), (x + 0, y + 16), (x + 15, y + 18)], fill=color)
    else:
        draw.pieslice((x + 6, y + 6, x + 42, y + 42), 270, 360, fill=color)
        draw.pieslice((x + 6, y + 6, x + 42, y + 42), 0, 270, fill="#1f6feb")
    draw.text((x + 58, y + 6), title, font=FONT_H2, fill=color)


def draw_amount_top(image, draw, analysis, x, y, w, h):
    labels = analysis.get("labels", {})
    rounded(draw, (x, y, x + w, y + h), CARD, radius=14)
    draw_section_title(draw, x + 20, y + 20, "trophy", labels.get("amount_top", "金额 Top"), BLUE)
    rows = (analysis.get("top_spend_days") or analysis.get("top_purchases") or [])[:3]
    row_y = y + 86
    for idx, item in enumerate(rows, start=1):
        if idx > 1:
            draw.line((x + 18, row_y - 14, x + w - 18, row_y - 14), fill=LINE, width=1)
        draw.ellipse((x + 20, row_y + 22, x + 52, row_y + 54), fill=BLUE)
        center_text(draw, (x + 20, row_y + 22, x + 52, row_y + 54), str(idx), FONT_BODY, "#ffffff")
        text_x = x + 70
        title_width = w - 96
        raw_title = item.get("display_title") or item.get("title", labels.get("untitled", ""))
        title_lines = wrap(" ".join(str(raw_title).split()), width=24)[:2] or [""]
        if len(wrap(" ".join(str(raw_title).split()), width=24)) > 2:
            title_lines[-1] = title_lines[-1].rstrip(".") + "..."
        for line_index, line in enumerate(title_lines):
            draw.text((text_x, row_y + 2 + line_index * 21), fit_text_width(draw, line, FONT_BODY, title_width), font=FONT_BODY, fill=INK)
        draw.text((text_x, row_y + 52), item.get("amount", ""), font=FONT_H3, fill=BLUE)
        draw.text((text_x, row_y + 78), item.get("subtitle") or item.get("category", ""), font=FONT_SMALL, fill=MUTED)
        row_y += 112


def draw_repeat_top(draw, analysis, x, y, w, h):
    labels = analysis.get("labels", {})
    rounded(draw, (x, y, x + w, y + h), CARD, radius=14)
    draw_section_title(draw, x + 20, y + 20, "repeat", labels.get("repeat_purchase_top", "复购最多"), BLUE)
    rows = (analysis.get("repeat_purchase_top") or [])[:3]
    row_y = y + 86
    if not rows:
        draw.text((x + 20, row_y), labels.get("no_repeat_purchase_data", "暂无复购数据"), font=FONT_BODY, fill=MUTED)
        return
    for idx, item in enumerate(rows, start=1):
        if idx > 1:
            draw.line((x + 18, row_y - 14, x + w - 18, row_y - 14), fill=LINE, width=1)
        draw.ellipse((x + 20, row_y + 22, x + 52, row_y + 54), fill=BLUE)
        center_text(draw, (x + 20, row_y + 22, x + 52, row_y + 54), str(idx), FONT_BODY, "#ffffff")
        text_x = x + 70
        title_width = w - 94
        raw_title = item.get("display_title") or item.get("title", labels.get("untitled", ""))
        title_lines = wrap(" ".join(str(raw_title).split()), width=22)[:2] or [""]
        if len(wrap(" ".join(str(raw_title).split()), width=22)) > 2:
            title_lines[-1] = title_lines[-1].rstrip(".") + "..."
        for line_index, line in enumerate(title_lines):
            draw.text((text_x, row_y + 2 + line_index * 21), fit_text_width(draw, line, FONT_BODY, title_width), font=FONT_BODY, fill=INK)
        draw.text((text_x, row_y + 52), item.get("amount", ""), font=FONT_H3, fill=BLUE)
        draw.text((text_x, row_y + 78), item.get("subtitle", ""), font=FONT_SMALL, fill=MUTED)
        row_y += 112


def draw_monthly(draw, analysis, x, y, w, h):
    labels = analysis.get("labels", {})
    rounded(draw, (x, y, x + w, y + h), CARD, radius=14)
    draw_section_title(draw, x + 20, y + 20, "chart", labels.get("monthly_ranking", "月度排序"), BLUE)
    rows = (analysis.get("monthly_totals") or [])[:5]
    max_amount = max([parse_amount(item.get("amount", "")) for item in rows] or [0])
    row_y = y + 98
    for item in rows:
        draw.text((x + 20, row_y), item.get("month", ""), font=FONT_BODY, fill=INK)
        bar_x, bar_y, bar_w = x + 98, row_y + 5, max(92, w - 118)
        rounded(draw, (bar_x, bar_y, bar_x + bar_w, bar_y + 18), "#edf2f7", outline="#edf2f7", radius=5)
        width = max(4, int(bar_w * parse_amount(item.get("amount", "")) / max_amount)) if max_amount else 4
        rounded(draw, (bar_x, bar_y, bar_x + width, bar_y + 18), BLUE, outline=BLUE, radius=5)
        if analysis.get("language") == "en":
            count = f"{item.get('transaction_count', item.get('order_count', 0))} transactions, {item.get('item_count', 0)} items"
        else:
            count = f"{item.get('transaction_count', item.get('order_count', 0))} 笔交易，{item.get('item_count', 0)} 件物品"
        draw.text((x + 20, row_y + 27), item.get("amount", ""), font=FONT_BODY, fill=BLUE)
        draw.text((x + 132, row_y + 29), fit_text_width(draw, count, FONT_SMALL, w - 154), font=FONT_SMALL, fill=MUTED)
        row_y += 62


def draw_category_icon(draw, x, y, category_key):
    draw.ellipse((x, y, x + 58, y + 58), fill=BLUE_BG)
    if "Automotive" in category_key:
        draw.ellipse((x + 12, y + 20, x + 46, y + 46), outline=BLUE, width=5)
        draw.ellipse((x + 24, y + 32, x + 34, y + 42), fill=BLUE)
    elif "Grocery" in category_key:
        draw.polygon([(x + 18, y + 18), (x + 44, y + 18), (x + 38, y + 48), (x + 24, y + 48)], fill=BLUE)
        draw.line((x + 24, y + 26, x + 38, y + 26), fill="#ffffff", width=3)
    elif "Household" in category_key:
        draw.rounded_rectangle((x + 16, y + 14, x + 42, y + 48), radius=6, outline=BLUE, width=4)
        draw.line((x + 23, y + 24, x + 35, y + 24), fill=BLUE, width=3)
    else:
        draw.polygon([(x + 29, y + 14), (x + 48, y + 31), (x + 40, y + 31), (x + 40, y + 48), (x + 18, y + 48), (x + 18, y + 31), (x + 10, y + 31)], fill=BLUE)


def draw_generated_category_image(draw, x, y, w, h, category_key):
    bg, accent, secondary = png_category_palette(category_key)
    rounded(draw, (x + 3, y + 4, x + w + 1, y + h + 2), "#d9e4f2", radius=11)
    rounded(draw, (x, y, x + w, y + h), bg, outline="#c9d9f0", radius=11)
    draw.rounded_rectangle((x + 4, y + 4, x + w - 4, y + h - 4), radius=8, outline="#ffffff", width=1)
    draw.ellipse((x + w - 33, y + 4, x + w + 7, y + 44), fill="#ffffff")
    draw.ellipse((x + 7, y + h - 22, x + 29, y + h), fill="#ffffff")
    draw.line((x + 12, y + 13, x + 45, y + 7), fill="#ffffff", width=3)
    draw.arc((x + 10, y + h - 19, x + w - 8, y + h + 17), 198, 330, fill="#d8e5f5", width=2)
    rounded(draw, (x + 13, y + 13, x + w - 8, y + h - 7), "#f9fbff", radius=13)
    if category_key == "Fuel":
        draw.rounded_rectangle((x + 18, y + 12, x + 40, y + 48), radius=4, fill="#ffffff", outline=accent, width=3)
        draw.rectangle((x + 24, y + 19, x + 35, y + 27), fill="#dbeafe", outline=accent, width=2)
        draw.line((x + 41, y + 21, x + 52, y + 28, x + 52, y + 45), fill=accent, width=3)
        draw.ellipse((x + 56, y + 28, x + 74, y + 48), outline=secondary, width=3)
    elif category_key == "Meat & Seafood":
        draw.ellipse((x + 12, y + 18, x + 48, y + 48), fill="#ffffff", outline=accent, width=3)
        draw.arc((x + 22, y + 24, x + 46, y + 42), 190, 340, fill=accent, width=3)
        draw.polygon([(x + 48, y + 40), (x + 72, y + 30), (x + 78, y + 40), (x + 72, y + 50)], fill="#ffffff", outline=secondary)
        draw.ellipse((x + 66, y + 38, x + 69, y + 41), fill=secondary)
    elif category_key == "Household Essentials":
        draw.rounded_rectangle((x + 18, y + 12, x + 42, y + 50), radius=5, fill="#ffffff", outline=accent, width=3)
        draw.line((x + 24, y + 26, x + 36, y + 26), fill=accent, width=3)
        draw.line((x + 24, y + 36, x + 36, y + 36), fill=accent, width=3)
        draw.ellipse((x + 50, y + 24, x + 76, y + 50), fill="#ffffff", outline=secondary, width=3)
    elif category_key == "Pantry & Snacks":
        draw.rounded_rectangle((x + 14, y + 22, x + 34, y + 50), radius=4, fill="#ffffff", outline=accent, width=3)
        draw.polygon([(x + 45, y + 15), (x + 68, y + 15), (x + 74, y + 50), (x + 40, y + 50)], fill="#ffffff", outline=secondary)
        draw.line((x + 48, y + 29, x + 66, y + 29), fill=secondary, width=3)
        draw.line((x + 47, y + 39, x + 68, y + 39), fill=secondary, width=3)
    elif category_key == "Beverages":
        draw.rounded_rectangle((x + 20, y + 13, x + 38, y + 50), radius=5, fill="#ffffff", outline=accent, width=3)
        draw.rectangle((x + 23, y + 29, x + 35, y + 41), fill="#dbeafe")
        draw.rounded_rectangle((x + 50, y + 22, x + 70, y + 50), radius=5, fill="#ffffff", outline=secondary, width=3)
    elif category_key == "Dairy & Eggs":
        draw.polygon([(x + 16, y + 20), (x + 38, y + 20), (x + 44, y + 31), (x + 44, y + 50), (x + 16, y + 50)], fill="#ffffff", outline=accent)
        draw.line((x + 28, y + 20, x + 44, y + 31), fill=accent, width=3)
        draw.ellipse((x + 52, y + 30, x + 66, y + 50), fill="#ffffff", outline=secondary, width=3)
        draw.ellipse((x + 64, y + 30, x + 78, y + 50), fill="#ffffff", outline=secondary, width=3)
    elif category_key == "Fresh Produce":
        draw.ellipse((x + 43, y + 27, x + 72, y + 54), fill="#ffffff", outline=secondary, width=3)
        draw.arc((x + 18, y + 14, x + 60, y + 44), 210, 20, fill=accent, width=4)
        draw.line((x + 38, y + 30, x + 32, y + 52), fill=accent, width=4)
    elif category_key == "Pet":
        draw.ellipse((x + 16, y + 35, x + 66, y + 53), fill="#ffffff", outline=accent, width=3)
        for cx, cy, r in [(31, 22, 5), (51, 22, 5), (41, 20, 7), (41, 32, 10)]:
            draw.ellipse((x + cx - r, y + cy - r, x + cx + r, y + cy + r), fill=secondary)
    elif category_key == "Health & Personal Care":
        draw.polygon([(x + 14, y + 38), (x + 50, y + 18), (x + 62, y + 38), (x + 26, y + 56)], fill="#ffffff", outline=accent)
        draw.line((x + 25, y + 35, x + 36, y + 55), fill=accent, width=3)
        draw.rounded_rectangle((x + 57, y + 14, x + 77, y + 38), radius=4, fill="#ffffff", outline=secondary, width=3)
        draw.line((x + 67, y + 19, x + 67, y + 33), fill=secondary, width=3)
        draw.line((x + 61, y + 26, x + 73, y + 26), fill=secondary, width=3)
    elif category_key == "Prepared Foods":
        draw.rounded_rectangle((x + 13, y + 28, x + 58, y + 47), radius=10, fill="#ffffff", outline=accent, width=3)
        draw.line((x + 22, y + 38, x + 50, y + 38), fill=secondary, width=6)
        draw.arc((x + 52, y + 18, x + 80, y + 54), 270, 90, fill=secondary, width=3)
    else:
        draw_category_icon(draw, x + 12, y, category_key)


def png_category_palette(category_key):
    palettes = {
        "Fuel": ("#eef6ff", "#0f5bd7", "#39a35b"),
        "Meat & Seafood": ("#fff1f2", "#c2410c", "#0f5bd7"),
        "Household Essentials": ("#eef6ff", "#0f5bd7", "#16a34a"),
        "Pantry & Snacks": ("#fff7ed", "#b45309", "#0f5bd7"),
        "Beverages": ("#eff6ff", "#0f5bd7", "#e31837"),
        "Dairy & Eggs": ("#f8fafc", "#2563eb", "#d97706"),
        "Fresh Produce": ("#f0fdf4", "#15803d", "#f97316"),
        "Pet": ("#f5f3ff", "#6d28d9", "#f59e0b"),
        "Health & Personal Care": ("#fdf2f8", "#be185d", "#0f5bd7"),
        "Prepared Foods": ("#fff7ed", "#c2410c", "#16a34a"),
    }
    return palettes.get(category_key, ("#eef3ff", BLUE, "#64748b"))


def draw_categories(draw, analysis, x, y, w, h):
    labels = analysis.get("labels", {})
    rounded(draw, (x, y, x + w, y + h), CARD, radius=14)
    draw_section_title(draw, x + 20, y + 20, "pie", labels.get("category_top", "类别 Top"), BLUE)
    row_y = y + 86
    for idx, item in enumerate((analysis.get("category_totals") or [])[:4]):
        if idx:
            draw.line((x + 20, row_y - 14, x + w - 20, row_y - 14), fill=LINE, width=1)
        draw_generated_category_image(draw, x + 20, row_y, 82, 58, item.get("category_key", ""))
        draw.text((x + 118, row_y + 17), fit_text_width(draw, item.get("category", ""), FONT_BODY, w - 236), font=FONT_BODY, fill=INK)
        amount = item.get("amount", "")
        bbox = draw.textbbox((0, 0), amount, font=FONT_BODY)
        draw.text((x + w - 24 - (bbox[2] - bbox[0]), row_y + 17), amount, font=FONT_BODY, fill=BLUE)
        row_y += 76


def render_png(analysis: dict, output_path: str, background_path: str | None = None) -> str:
    if background_path and os.path.exists(background_path):
        image = Image.open(background_path).convert("RGBA").resize((W, H))
        overlay = Image.new("RGBA", (W, H), (251, 253, 255, 224))
        image = Image.alpha_composite(image, overlay)
    else:
        image = Image.new("RGBA", (W, H), PAGE)
    draw = ImageDraw.Draw(image)
    labels = analysis.get("labels") or {}
    summary = analysis.get("summary", {})

    draw_title(draw, labels.get("report_title", "Costco 购买整理报告"))
    y = 110
    gap = 16
    widths = [354, 290, 290, 438]
    x = MARGIN
    metric(draw, x, y, widths[0], 146, labels.get("total_spend", "总花费"), summary.get("total_spend", ""), "money")
    x += widths[0] + gap
    metric(draw, x, y, widths[1], 146, labels.get("transaction_count", labels.get("order_count", "交易数")), summary.get("transaction_count", summary.get("order_count", 0)), "receipt")
    x += widths[1] + gap
    metric(draw, x, y, widths[2], 146, labels.get("item_count", "物品数"), summary.get("item_count", 0), "cube")
    x += widths[2] + gap
    metric(draw, x, y, widths[3], 146, labels.get("date_range", "日期范围"), summary.get("date_range", ""), "calendar")

    draw_membership(image, draw, analysis, 274)
    bottom_y, bottom_h = 528, 440
    card_gap = 16
    card_w = (W - (MARGIN * 2) - (card_gap * 3)) // 4
    draw_amount_top(image, draw, analysis, MARGIN, bottom_y, card_w, bottom_h)
    draw_repeat_top(draw, analysis, MARGIN + (card_w + card_gap), bottom_y, card_w, bottom_h)
    draw_monthly(draw, analysis, MARGIN + (card_w + card_gap) * 2, bottom_y, card_w, bottom_h)
    draw_categories(draw, analysis, MARGIN + (card_w + card_gap) * 3, bottom_y, card_w, bottom_h)

    footer = labels.get("safety_footer", "")
    draw.text((MARGIN, H - 36), footer, font=FONT_SMALL, fill=SUBTLE)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    image.convert("RGB").save(output_path, "PNG")
    return output_path


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in {"-h", "--help"}:
        print("Usage: build_image_report.py <analysis.json> <output.png> [background.png]")
        return 0
    with open(argv[0], "r", encoding="utf-8") as handle:
        analysis = json.load(handle)
    background = argv[2] if len(argv) > 2 else None
    print(render_png(analysis, argv[1], background))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
