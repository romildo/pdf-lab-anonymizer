from __future__ import annotations

import re

NAME = "biofast"
DESCRIPTION = "Biofast examination reports and longitudinal reports."
DEFAULTS = {"line_y_tolerance": 2.0}

# First-page patient fields: leave the original clinical/demographic values
# untouched. Coordinates are PDF points, measured from the top-left corner.
FIELD_RULES = [
    {
        "description": "Replace patient name field",
        "rect": [114.0, 100.0, 569.0, 112.0],
        "replacement": "Paciente A",
        "preserve_style": True,
        "fontname": "helv",
        "fontsize": 8.0,
        "pages": "1",
    },
    {
        "description": "Remove patient/order identifier",
        "rect": [466.0, 112.5, 569.0, 127.0],
        "replacement": "",
        "pages": "1",
    },
    {
        "description": "Remove physician value",
        "rect": [114.0, 124.0, 465.0, 136.0],
        "replacement": "",
        "pages": "1",
    },
    {
        "description": "Remove collection unit value",
        "rect": [114.0, 136.0, 569.0, 148.0],
        "replacement": "",
        "pages": "1",
    },
    {
        "description": "Remove insurance plan value",
        "rect": [114.0, 148.0, 419.0, 160.0],
        "replacement": "",
        "pages": "1",
    },
]

GRAPHIC_AREA_RULES = []
AREA_RULES = [
    {
        "description": "Remove first-page emission and laboratory contact details",
        "rect": [418.0, 0.0, None, 86.0],
        "pages": "1",
    },
    {
        "description": "Remove repeated header on regular continuation pages",
        "rect": [0.0, 0.0, None, 166.0],
        "pages": "2-",
        "regular_continuation": True,
    },
    {
        "description": "Remove institutional footer and signature graphics",
        "rect": [0.0, 675.0, None, None],
        "pages": "all",
    },
]
TEXT_RULES = [
    {
        "description": "Remove examination release professional line",
        "pattern": r"(?i)^\s*Liberado\s+por\s*:\s*.*$",
        "replacement": "",
        "pages": "all",
        "pad": 0.35,
    },
]
STAMP_RULES = []


def _layout(page):
    """Recognize the patient band or the longitudinal table in the top region."""
    text = page.get_text("text", clip=(0, 86, page.rect.width, 166))
    if re.search(r"\bSr\s*\(a\)\s*:", text, re.I) and re.search(r"\bNasc\s*:", text, re.I):
        return "regular"
    if re.search(r"\bLAUDO\s+EVOLUTIVO\b", text, re.I):
        return "longitudinal"
    raise ValueError(f"Unrecognized Biofast header on page {page.number + 1}; check the report layout")


def _performing_unit_rects(page):
    """Remove NTO address lines and their immediately associated CNES number.

    A bare seven-digit number elsewhere may be a clinical result and must not
    be removed. Match the next line only if it is directly below the address.
    """
    lines = []
    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text:
                lines.append((line["bbox"], text))
    for rect, text in lines:
        if not re.match(r"(?i)^NTO\b.*\bCNES\s*:", text):
            continue
        yield rect
        # The identifier can be on the same line or on the next left-aligned line.
        if not re.search(r"(?i)CNES\s*:\s*$", text):
            continue
        candidates = [
            r for r, t in lines
            if re.fullmatch(r"\d{7}", t)
            and abs(r[0] - rect[0]) <= 3
            and 0 <= r[1] - rect[3] <= 5
        ]
        if candidates:
            yield min(candidates, key=lambda r: r[1])


def prepare_document(profile, doc, pages):
    """Resolve layout-dependent rules before the shared engine builds its plan."""
    regular = []
    longitudinal = []
    for i in sorted(pages):
        page = doc[i]
        layout = _layout(page)
        if layout == "regular":
            if i > 0:
                regular.append(str(i + 1))
        elif i == 0:
            # A standalone longitudinal report has no patient band to redact.
            for rule in profile.field_rules:
                rule["enabled"] = False
        else:
            longitudinal.append(str(i + 1))
        for x0, y0, x1, y1 in _performing_unit_rects(page):
            profile.area_rules.append({
                "description": "Remove performing unit address/CNES",
                "rect": [x0 - 0.3, y0 - 0.3, x1 + 0.3, y1 + 0.3],
                "pages": str(i + 1),
            })
    for rule in profile.area_rules:
        if rule.get("regular_continuation"):
            rule["enabled"] = bool(regular) and rule.get("enabled", True)
            if regular:
                rule["pages"] = ",".join(regular)
    if longitudinal:
        profile.area_rules.append({
            "description": "Remove institutional band on longitudinal pages",
            "rect": [0.0, 0.0, None, 86.0],
            "pages": ",".join(longitudinal),
        })
