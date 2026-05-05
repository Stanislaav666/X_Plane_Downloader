from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom import minidom
try:
    from .sign_renderer import _parse_sign_code
except ImportError:
    from sign_renderer import _parse_sign_code

SECTION_TO_PARTTYPE = {
    "R": "hold",
    "Y": "destination",
    "L": "locationwborder",
    "B": "distanceremaining",
}

ARROW_TO_XML = {
    "l": "HasArrowWest",
    "r": "HasArrowEast",
    "u": "HasArrowNorth",
    "d": "HasArrowSouth",
    "lu": "HasArrowNorthWest",
    "ru": "HasArrowNorthEast",
    "ld": "HasArrowSouthWest",
    "rd": "HasArrowSouthEast",
}

ALL_ARROWS = [
    "HasArrowSouthWest", "HasArrowWest", "HasArrowNorthWest",
    "HasArrowNorth", "HasArrowNorthEast", "HasArrowEast", "HasArrowSouthEast",
]

TEXTURE_DIR = "C:/Presagis/Suite22/Creator_22_0/config/signs/textures/airport/"

FAA_TEXTURES = [
    "signs_bk_y.rgb", "signs_dist.rgb", "signs_w_r_faa.rgb", "signs_y_bk.rgb",
    "lightpool_yell_M.rgb", "lightpool_yell_orange.rgb",
    "box_black.rgb", "box_brown.rgb", "box_white.rgb", "box_yellow.rgb",
    "frame_black.rgb",
]

ICAO_TEXTURES = [
    "signs_bk_y.rgb", "signs_dist.rgb", "signs_w_r.rgb", "signs_y_bk.rgb",
    "lightpool_yell_M.rgb", "lightpool_yell_orange.rgb",
    "box_black.rgb", "box_brown.rgb", "box_white.rgb", "box_yellow.rgb",
    "frame_black.rgb",
]


def _segment_to_sign_parts(segment):
    part_type = SECTION_TO_PARTTYPE.get(segment["section"], "locationwborder")
    parts = []
    current_text = []
    current_arrows = set()

    def flush():
        if current_text or current_arrows:
            parts.append({
                "type": part_type,
                "text": "".join(current_text),
                "arrows": set(current_arrows),
            })
            current_text.clear()
            current_arrows.clear()

    for item in segment["items"]:
        if isinstance(item, str):
            current_text.append(item)
        elif isinstance(item, tuple):
            if item[0] == "arrow":
                xml_name = ARROW_TO_XML.get(item[1])
                if xml_name:
                    current_arrows.add(xml_name)
            elif item[0] == "separator":
                flush()
            elif item[0] == "space":
                current_text.append(" ")

    flush()
    return parts


def _add_sign_part_element(parent, part):
    sp = SubElement(parent, "SignPart")

    el = SubElement(sp, "PartType")
    el.set("type", "string")
    el.text = part["type"]

    for cat in ["CatTypeI", "CatTypeII", "CatTypeIII"]:
        el = SubElement(sp, cat)
        el.set("type", "int")
        el.text = "0"

    el = SubElement(sp, "PartText")
    el.set("type", "string")
    el.text = part["text"]

    for arrow_name in ALL_ARROWS:
        el = SubElement(sp, arrow_name)
        el.set("type", "int")
        el.text = "1" if arrow_name in part["arrows"] else "0"

    el = SubElement(sp, "DistanceRemainingOneHalf")
    el.set("type", "int")
    el.text = "0"

    for spacing in ["LeadSpacing", "TailSpacing"]:
        el = SubElement(sp, spacing)
        el.set("type", "double")
        el.text = "0.000000"


def _add_texture_filenames(parent, tag, textures):
    container = SubElement(parent, tag)
    for tex in textures:
        el = SubElement(container, "TextureFilename")
        el.set("type", "string")
        el.text = TEXTURE_DIR + tex


def _add_setting(parent, tag, typ, value):
    el = SubElement(parent, tag)
    el.set("type", typ)
    el.text = str(value)


def generate_creator_xml(sign_code):
    sides = _parse_sign_code(sign_code)
    if not sides or not any(sides):
        return None

    root = Element("BuilderXML")
    sign = SubElement(root, "Sign")
    sign.set("Version", "1.0")

    _add_setting(sign, "SignType", "int", 0)

    airport = SubElement(sign, "AirportSign")
    _add_texture_filenames(airport, "FAATextureFilenames", FAA_TEXTURES)
    _add_texture_filenames(airport, "ICAOTextureFilenames", ICAO_TEXTURES)

    _add_setting(airport, "GlyphGeometryFilename", "string",
                 "C:/Presagis/Suite22/Creator_22_0/config/signs/airportglyphs.flt")
    _add_setting(airport, "CustomSize", "double", "304.000000")
    _add_setting(airport, "BoxThickness", "double", "0.200000")
    _add_setting(airport, "BoxFrameWidth", "double", "0.050000")
    _add_setting(airport, "LegHeight", "double", "0.200000")
    _add_setting(airport, "LegWidth", "double", "0.200000")
    _add_setting(airport, "LegThickness", "double", "0.200000")
    _add_setting(airport, "TopBottomSpacing", "double", "0.000000")
    _add_setting(airport, "BuildLightBox", "int", 1)
    _add_setting(airport, "BuildBlackFrame", "int", 1)
    _add_setting(airport, "KeepBottoms", "int", 1)
    _add_setting(airport, "FlatShading", "int", 1)
    _add_setting(airport, "FlatShadeBox", "int", 1)
    _add_setting(airport, "UsePreviousLeadTailSpacing", "int", 1)
    _add_setting(airport, "FillerOnBack", "int", 1954047348)
    _add_setting(airport, "FillerLocation", "int", 1936941871)
    _add_setting(airport, "FillerWidth", "double", "0.000000")
    _add_setting(airport, "StandardType", "string", "FAA")
    _add_setting(airport, "UseExtendedMaterial", "int", 0)
    _add_setting(airport, "UsePolyFont", "int", 0)
    _add_setting(airport, "PolyFontFile", "string", "")
    _add_setting(airport, "PolyFontResolution", "int", 1)
    _add_setting(airport, "SignSize", "string", "size15")
    _add_setting(airport, "DistanceRemainingSignSize", "string", "size25")
    _add_setting(airport, "BoxColorType", "string", "black")
    _add_setting(airport, "LightPoolType", "string", "none")

    front_el = SubElement(airport, "SignFront")
    if len(sides) >= 1:
        for segment in sides[0]:
            for part in _segment_to_sign_parts(segment):
                _add_sign_part_element(front_el, part)

    back_el = SubElement(airport, "SignBack")
    if len(sides) >= 2:
        for segment in sides[1]:
            for part in _segment_to_sign_parts(segment):
                _add_sign_part_element(back_el, part)

    raw = tostring(root, encoding="unicode")
    pretty = minidom.parseString(raw).toprettyxml(indent="", newl="\n")
    lines = [l for l in pretty.splitlines() if not l.startswith("<?xml")]
    return "\n".join(lines) + "\n"
