import json
import re
from pathlib import Path

from ingest import FRONT_MATTER_PAGES, PDF_PATH, extract_pages


MAX_CHARS = 1200
REFERENCES_FIRST = 1157
CHUNKS_PATH = Path("./data/chunks.json")
HEADING_KINDS = ("section", "subsection", "label")


def eligible_pages(pages):
    return [
        p
        for p in pages
        if FRONT_MATTER_PAGES < p["pdf_page"] < REFERENCES_FIRST and p["lines"]
    ]


def section_number(subsection, section):
    for heading in (subsection, section):
        if heading:
            match = re.match(r"\d+(?:\.\d+)*", heading)
            if match:
                return match.group()
    return None


def make_chunk(heads, cur):
    if not cur["lines"]:
        return None

    parts = [heads["chapter"], heads["section"], heads["subsection"], heads["label"]]
    text = "\n".join(cur["lines"])

    return {
        "chapter": heads["chapter"],
        "section_number": section_number(heads["subsection"], heads["section"]),
        "heading_path": " > ".join(part for part in parts[1:] if part),
        "page": cur["page"],
        "page_end": cur["page_end"],
        "pdf_page": cur["pdf_page"],
        "text": text,
        "embed_text": " > ".join(part for part in parts if part) + "\n" + text,
    }


def build_chunks(pages):
    chunks = []
    heads = {"chapter": None, "section": None, "subsection": None, "label": None}
    cur = {"lines": [], "size": 0, "page": None, "page_end": None, "pdf_page": None}
    last_heading = None

    def flush():
        chunk = make_chunk(heads, cur)

        if chunk:
            chunks.append(chunk)

        cur.update(lines=[], size=0, page=None, page_end=None, pdf_page=None)

    for p in eligible_pages(pages):
        chapter = p["chapter"] or "Appendix"

        if chapter != heads["chapter"]:
            flush()
            heads.update(chapter=chapter, section=None, subsection=None, label=None)
            last_heading = None

        for item in p["lines"]:
            kind = item["kind"]
            text = item["text"]

            if kind in HEADING_KINDS:
                continues = (
                    kind != "label"
                    and last_heading == kind
                    and not re.match(r"\d", text)
                )

                if continues:
                    heads[kind] += " " + text
                    continue

                flush()
                heads[kind] = text

                if kind == "section":
                    heads["subsection"] = None

                if kind in ("section", "subsection"):
                    heads["label"] = None

                last_heading = kind
                continue

            last_heading = None

            if cur["lines"] and cur["size"] + len(text) > MAX_CHARS:
                flush()

            if not cur["lines"]:
                cur["page"] = p["printed_page"]
                cur["pdf_page"] = p["pdf_page"]

            cur["lines"].append(text)
            cur["size"] += len(text) + 1
            cur["page_end"] = p["printed_page"]

    flush()

    for number, chunk in enumerate(chunks):
        chunk["id"] = number

    return chunks


def check_chunks(pages, chunks):
    body = "".join(
        item["text"]
        for p in eligible_pages(pages)
        for item in p["lines"]
        if item["kind"] == "body"
    )
    chunked = "".join(c["text"] for c in chunks)
    return "".join(body.split()) == "".join(chunked.split())


def save_chunks(chunks, path):
    path.parent.mkdir(exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(chunks, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    pages = extract_pages(PDF_PATH)
    chunks = build_chunks(pages)

    sizes = sorted(len(c["text"]) for c in chunks)
    print("chunks:", len(chunks))
    print("shortest, median, longest:", sizes[0], sizes[len(sizes) // 2], sizes[-1])
    print("over the limit:", sum(1 for s in sizes if s > MAX_CHARS))
    print("text preserved:", check_chunks(pages, chunks))
    print("without a section number:", sum(1 for c in chunks if not c["section_number"]))

    for c in chunks:
        if c["section_number"] == "1.1.1":
            print(c["id"], c["section_number"], "|", c["heading_path"], "| p.", c["page"], "-", c["page_end"], "|", len(c["text"]))
            print("   ", repr(c["text"][:120]))

    save_chunks(chunks, CHUNKS_PATH)
    print("saved", CHUNKS_PATH)
