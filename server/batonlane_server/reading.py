"""The text in a file that somebody uploaded, for the server's own agent.

Files come from people, so nothing in here trusts them: what cannot be read is None, and there is a limit to how much is
unpacked and how much text comes out.
"""

import io
import logging
import re
import zipfile
from xml.etree import ElementTree

log = logging.getLogger("batonlane")
MOST = 1_000_000  # characters. Whoever needs more of a file has to work on it with a real tool
MOST_UNPACKED = 200 * 1024 * 1024
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def text_of(name: str, data: bytes) -> str | None:
    """None: it has no text that can be read."""
    try:
        if data.startswith(b"%PDF-"):
            return _pdf(data)
        if data.startswith(b"PK\x03\x04"):
            return _office(data)
    except Exception as e:  # noqa: BLE001  a broken file, or one that is protected by a password
        log.info("%s cannot be read: %r", name, e)
        return None
    return _plain(data)


def _plain(data: bytes) -> str | None:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    if b"\0" in data[:8000]:
        return None
    for encoding in ("utf-8-sig", "cp950"):  # cp950: Big5, as Windows in Taiwan writes it
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", "replace")


def _join(parts) -> str | None:
    found, size = [], 0
    for p in parts:
        found.append(p)
        size += len(p) + 1
        if size > MOST:
            found.append("(the rest of the file is left out)")
            break
    return "\n".join(found) if any(p.strip() for p in found) else None


def _pdf(data: bytes) -> str | None:
    from pypdf import PdfReader

    pages = PdfReader(io.BytesIO(data)).pages
    texts = ((i, (p.extract_text() or "").strip()) for i, p in enumerate(pages, 1))
    return _join(f"--- page {i} ---\n{t}" for i, t in texts if t)  # a scan has pages, but no text


def _office(data: bytes) -> str | None:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist()) > MOST_UNPACKED:
            return None
        names = set(z.namelist())
        if "xl/workbook.xml" in names:
            return _join(_sheets(data))
        if "word/document.xml" in names:
            return _join(_paragraphs(ElementTree.fromstring(z.read("word/document.xml"))))
        slides = [n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        slides.sort(key=lambda n: int(re.sub(r"\D", "", n)))
        return _join(_slide(i, ElementTree.fromstring(z.read(n))) for i, n in enumerate(slides, 1))


def _sheets(data: bytes):
    from openpyxl import load_workbook

    book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    for sheet in book.worksheets:
        yield f"--- sheet {sheet.title} ---"
        for row in sheet.iter_rows(values_only=True):
            cells = ["" if v is None else str(v).replace("\t", " ").replace("\n", " ") for v in row]
            if any(cells):
                yield "\t".join(cells).rstrip("\t")


def _paragraphs(root):
    """Paragraphs in order, and the cells of a table row on one line."""

    def words(e) -> str:
        return "".join(
            (x.text or "")
            if x.tag == W + "t"
            else "\t"
            if x.tag == W + "tab"
            else "\n"
            if x.tag == W + "br"
            else ""
            for x in e.iter()
        )

    def walk(e):
        for x in e:
            if x.tag == W + "p":
                yield words(x)
            elif x.tag == W + "tr":
                yield "\t".join(" ".join(words(p) for p in c.iter(W + "p")) for c in x.iter(W + "tc"))
            else:
                yield from walk(x)

    return walk(root)


def _slide(i: int, root) -> str:
    lines = ["".join(t.text or "" for t in p.iter(A + "t")) for p in root.iter(A + "p")]
    return "\n".join([f"--- slide {i} ---", *(x for x in lines if x.strip())])
