import re
import pymupdf
from collections import Counter
from pathlib import Path


FRONT_MATTER_PAGES = 66
EXPECTED_PAGES = 1161
PDF_PATH = Path("./data/uganda_clinical_guidelines_2023.pdf")

BODY_LEFT = 30
BODY_RIGHT = 330
FOOTER_Y = 440
WHITE = 16777215

HEADING_FONT = "BrandingSF-Bold"
HEADING_SIZES = {11.5: "section", 10.0: "subsection", 9.0: "label"}
BULLETS = {"~", "\x89", "\x83", "\x81", "\x8d"}
SYMBOLS = "<>%/+=≥≤±µ°.,"


def is_wingdings(span):
    return span["font"].startswith("Wingdings")


def span_text(span):
    if not is_wingdings(span):
        return span["text"]

    glyph = span["text"].strip()

    if glyph in BULLETS:
        return "- "

    return "[symbol]" if glyph else ""


def line_kind(spans):
    first = next((s for s in spans if s["text"].strip()), spans[0])

    if first["font"] == HEADING_FONT:
        return HEADING_SIZES.get(round(first["size"], 1), "body")

    return "body"


def tidy(lines):
    result = []
    pending_bullet = False

    for item in lines:
        text = re.sub(r"[ \t]+", " ", item["text"]).strip()
        kind = item["kind"]

        if kind == "marker":
            pending_bullet = True
            continue

        if pending_bullet and kind == "body" and not text.startswith("- "):
            text = "- " + text
        pending_bullet = False

        if result and result[-1]["text"].endswith("\xad"):
            result[-1]["text"] = result[-1]["text"][:-1] + text
        else:
            result.append({"kind": kind, "text": text})

    for item in result:
        item["text"] = item["text"].replace("\xad", "")

    return result


def page_lines(page):
    lines = []
    raw = []
    printed_page = None
    chapter = None

    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue

        for line in block["lines"]:
            spans = [s for s in line["spans"] if s["color"] != WHITE]

            if not spans:
                continue

            text = "".join(span_text(s) for s in spans)
            stripped = text.strip()
            x0, y0, x1, y1 = line["bbox"]
            in_margin = x1 < BODY_LEFT or x0 > BODY_RIGHT

            if in_margin:
                if stripped.isdigit() and y0 > FOOTER_Y:
                    printed_page = int(stripped)
                elif stripped.startswith("CHAPTER"):
                    chapter = stripped
                continue

            if not stripped:
                continue

            if all(is_wingdings(s) for s in spans) and stripped == "-":
                kind = "marker"
            else:
                kind = line_kind(spans)

            lines.append({"kind": kind, "text": text})
            raw.append("".join(s["text"] for s in spans if not is_wingdings(s)))

    return tidy(lines), "\n".join(raw), printed_page, chapter


def extract_pages(pdf_path):
    pages_list = []

    with pymupdf.open(pdf_path) as doc:
        assert len(doc) == EXPECTED_PAGES, f"Expected {EXPECTED_PAGES} pages. Got {len(doc)}"

        for index, page in enumerate(doc):
            lines, raw, printed_page, chapter = page_lines(page)

            pages_list.append({
                "pdf_page": index + 1,
                "printed_page": printed_page,
                "chapter": chapter,
                "lines": lines,
                "text": "\n".join(item["text"] for item in lines),
                "raw": raw,
            })

    return pages_list


def digits(text):
    return "".join(ch for ch in text if ch.isdigit())


def check_pages(pages):
    problems = []

    for p in pages:
        if digits(p["raw"]) != digits(p["text"]):
            problems.append((p["pdf_page"], "digits"))

        for ch in SYMBOLS:
            if p["raw"].count(ch) != p["text"].count(ch):
                problems.append((p["pdf_page"], ch))

    return problems


if __name__ == "__main__":
    pages = extract_pages(PDF_PATH)
    print("problems:", check_pages(pages))

    kinds = Counter()
    for p in pages:
        if p["chapter"]:
            for item in p["lines"]:
                kinds[item["kind"]] += 1
    print(kinds)

    symbol_pages = [p["pdf_page"] for p in pages if "[symbol]" in p["text"]]
    print("pages with [symbol]:", len(symbol_pages), symbol_pages[:20])

    for item in pages[66]["lines"]:
        print(item["kind"], repr(item["text"]))

    print(pages[62]["text"][:400])
