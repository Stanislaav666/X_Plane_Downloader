from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import logging
import math

logger = logging.getLogger("XPlaneDownloader")

SECTION_STYLES = {
    "Y": {"bg": (255, 255, 0), "fg": (0, 0, 0), "border": (0, 0, 0)},
    "R": {"bg": (200, 0, 0), "fg": (255, 255, 255), "border": (200, 0, 0)},
    "L": {"bg": (0, 0, 0), "fg": (255, 255, 0), "border": (255, 255, 0)},
    "B": {"bg": (0, 0, 0), "fg": (255, 255, 255), "border": (255, 255, 255)},
}

ARROW_MAP = {
    "u": "^", "d": "v", "l": "<", "r": ">",
    "lu": "\\", "ru": "/", "ld": "/", "rd": "\\",
}


def _parse_sign_side(code):
    segments = []
    current_section = None
    current_text = []
    i = 0

    while i < len(code):
        ch = code[i]

        if ch == "{":
            end = code.find("}", i)
            if end == -1:
                current_text.append(ch)
                i += 1
                continue

            glyph = code[i + 1:end]
            parts = glyph.split(",")

            for part in parts:
                part = part.strip()

                if part.startswith("@"):
                    if current_text:
                        segments.append({
                            "section": current_section or "L",
                            "items": list(current_text),
                        })
                        current_text = []

                    section_code = part[1:]
                    if section_code in SECTION_STYLES:
                        current_section = section_code

                elif part.startswith("^"):
                    arrow_code = part[1:]
                    if arrow_code in ARROW_MAP:
                        current_text.append(("arrow", arrow_code))

                elif part == "no-entry":
                    current_text.append(("no-entry",))

            i = end + 1

        elif ch == "|":
            current_text.append(("separator",))
            i += 1

        elif ch == "_":
            current_text.append(("space",))
            i += 1

        else:
            current_text.append(ch)
            i += 1

    if current_text:
        if not current_section:
            current_section = "L"
        segments.append({
            "section": current_section,
            "items": list(current_text),
        })

    return segments


def _parse_sign_code(code):
    separator = "{@@}"
    sep_idx = code.find(separator)
    if sep_idx == -1:
        return [_parse_sign_side(code)]
    front = code[:sep_idx]
    back = code[sep_idx + len(separator):]
    sides = [_parse_sign_side(front)]
    back_segments = _parse_sign_side(back)
    if back_segments:
        sides.append(back_segments)
    return sides


def _get_font(size):
    for name in ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()


def _draw_arrow(draw, cx, cy, direction, color, size):
    head = size * 0.18
    shaft_len = size * 0.28
    shaft_w = max(2, int(size * 0.05))

    if direction == "u":
        tip = (cx, cy - shaft_len)
        points = [tip, (cx - head, tip[1] + head), (cx + head, tip[1] + head)]
        draw.polygon(points, fill=color)
        draw.line([(cx, tip[1] + head * 0.6), (cx, cy + shaft_len)], fill=color, width=shaft_w)
    elif direction == "d":
        tip = (cx, cy + shaft_len)
        points = [tip, (cx - head, tip[1] - head), (cx + head, tip[1] - head)]
        draw.polygon(points, fill=color)
        draw.line([(cx, tip[1] - head * 0.6), (cx, cy - shaft_len)], fill=color, width=shaft_w)
    elif direction == "l":
        tip = (cx - shaft_len, cy)
        points = [tip, (tip[0] + head, cy - head), (tip[0] + head, cy + head)]
        draw.polygon(points, fill=color)
        draw.line([(tip[0] + head * 0.6, cy), (cx + shaft_len, cy)], fill=color, width=shaft_w)
    elif direction == "r":
        tip = (cx + shaft_len, cy)
        points = [tip, (tip[0] - head, cy - head), (tip[0] - head, cy + head)]
        draw.polygon(points, fill=color)
        draw.line([(tip[0] - head * 0.6, cy), (cx - shaft_len, cy)], fill=color, width=shaft_w)
    elif direction == "lu":
        d = shaft_len * 0.7
        tip = (cx - d, cy - d)
        points = [tip, (tip[0] + head * 1.2, tip[1]), (tip[0], tip[1] + head * 1.2)]
        draw.polygon(points, fill=color)
        draw.line([(tip[0] + head * 0.4, tip[1] + head * 0.4), (cx + d, cy + d)], fill=color, width=shaft_w)
    elif direction == "ru":
        d = shaft_len * 0.7
        tip = (cx + d, cy - d)
        points = [tip, (tip[0] - head * 1.2, tip[1]), (tip[0], tip[1] + head * 1.2)]
        draw.polygon(points, fill=color)
        draw.line([(tip[0] - head * 0.4, tip[1] + head * 0.4), (cx - d, cy + d)], fill=color, width=shaft_w)
    elif direction == "ld":
        d = shaft_len * 0.7
        tip = (cx - d, cy + d)
        points = [tip, (tip[0] + head * 1.2, tip[1]), (tip[0], tip[1] - head * 1.2)]
        draw.polygon(points, fill=color)
        draw.line([(tip[0] + head * 0.4, tip[1] - head * 0.4), (cx + d, cy - d)], fill=color, width=shaft_w)
    elif direction == "rd":
        d = shaft_len * 0.7
        tip = (cx + d, cy + d)
        points = [tip, (tip[0] - head * 1.2, tip[1]), (tip[0], tip[1] - head * 1.2)]
        draw.polygon(points, fill=color)
        draw.line([(tip[0] - head * 0.4, tip[1] - head * 0.4), (cx - d, cy - d)], fill=color, width=shaft_w)


def _render_side(segments, height, font):
    padding_x = int(height * 0.2)
    border_w = 2
    sep_w = 2
    arrow_w = int(height * 0.6)
    space_w = int(height * 0.25)

    temp_img = Image.new("RGB", (1, 1))
    temp_draw = ImageDraw.Draw(temp_img)

    section_widths = []
    for seg in segments:
        w = padding_x
        for item in seg["items"]:
            if isinstance(item, str):
                bbox = temp_draw.textbbox((0, 0), item, font=font)
                w += bbox[2] - bbox[0]
            elif isinstance(item, tuple):
                if item[0] == "arrow":
                    w += arrow_w
                elif item[0] == "separator":
                    w += sep_w + padding_x * 2
                elif item[0] == "space":
                    w += space_w
                elif item[0] == "no-entry":
                    w += int(height * 0.7)
        w += padding_x
        section_widths.append(w)

    total_w = sum(section_widths)

    img = Image.new("RGB", (total_w, height), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    x_offset = 0
    for seg, seg_w in zip(segments, section_widths):
        style = SECTION_STYLES.get(seg["section"], SECTION_STYLES["L"])
        bg = style["bg"]
        fg = style["fg"]
        border_color = style["border"]

        draw.rectangle(
            [x_offset, 0, x_offset + seg_w - 1, height - 1],
            fill=bg,
        )
        draw.rectangle(
            [x_offset, 0, x_offset + seg_w - 1, height - 1],
            outline=border_color,
            width=border_w,
        )

        cx = x_offset + padding_x
        for item in seg["items"]:
            if isinstance(item, str):
                bbox = temp_draw.textbbox((0, 0), item, font=font)
                char_w = bbox[2] - bbox[0]
                text_y = (height - (bbox[3] - bbox[1])) // 2 - bbox[1]
                draw.text((cx, text_y), item, fill=fg, font=font)
                cx += char_w

            elif isinstance(item, tuple):
                if item[0] == "arrow":
                    arrow_cx = cx + arrow_w // 2
                    arrow_cy = height // 2
                    _draw_arrow(draw, arrow_cx, arrow_cy, item[1], fg, height)
                    cx += arrow_w

                elif item[0] == "separator":
                    cx += padding_x
                    draw.line(
                        [(cx, border_w + 2), (cx, height - border_w - 3)],
                        fill=fg, width=sep_w,
                    )
                    cx += sep_w + padding_x

                elif item[0] == "space":
                    cx += space_w

                elif item[0] == "no-entry":
                    ne_size = int(height * 0.7)
                    ne_r = ne_size // 2
                    ne_cx = cx + ne_r
                    ne_cy = height // 2
                    draw.ellipse(
                        [ne_cx - ne_r, ne_cy - ne_r, ne_cx + ne_r, ne_cy + ne_r],
                        outline=(255, 255, 255), width=3,
                    )
                    bar_len = int(ne_r * 0.7)
                    draw.line(
                        [(ne_cx - bar_len, ne_cy), (ne_cx + bar_len, ne_cy)],
                        fill=(255, 255, 255), width=3,
                    )
                    cx += ne_size

        x_offset += seg_w

    return img


def render_sign(code, output_path, height=60):
    sides = _parse_sign_code(code)
    if not sides or not any(sides):
        return False

    font = _get_font(int(height * 0.7))
    divider_w = max(4, int(height * 0.08))

    side_images = []
    for segments in sides:
        if segments:
            side_images.append(_render_side(segments, height, font))

    if not side_images:
        return False

    if len(side_images) == 1:
        img = side_images[0]
    else:
        total_w = sum(s.width for s in side_images) + divider_w
        img = Image.new("RGB", (total_w, height), (255, 255, 255))
        x = 0
        for i, side_img in enumerate(side_images):
            img.paste(side_img, (x, 0))
            x += side_img.width
            if i < len(side_images) - 1:
                x += divider_w

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(output_path), "PNG")
    return True


def generate_sign_images(signs_shapefile, output_dir):
    import fiona
    try:
        from .sign_xml_generator import generate_creator_xml
    except ImportError:
        from sign_xml_generator import generate_creator_xml

    output_dir = Path(output_dir)
    png_dir = output_dir / "png"
    xml_dir = output_dir / "xml"
    png_dir.mkdir(parents=True, exist_ok=True)
    xml_dir.mkdir(parents=True, exist_ok=True)

    generated = {}

    with fiona.open(str(signs_shapefile)) as src:
        for i, feature in enumerate(src):
            text = feature["properties"].get("text", "")
            if not text:
                continue

            base_name = f"sign_{i:04d}"

            try:
                png_path = png_dir / f"{base_name}.png"
                if render_sign(text, png_path):
                    generated[i] = str(png_path)
            except Exception as e:
                logger.warning(f"Failed to render sign {i} ({text}): {e}")

            try:
                xml = generate_creator_xml(text)
                if xml:
                    xml_path = xml_dir / f"{base_name}.xml"
                    xml_path.write_text(xml, encoding="utf-8")
            except Exception as e:
                logger.warning(f"Failed to generate XML for sign {i} ({text}): {e}")

    return generated
