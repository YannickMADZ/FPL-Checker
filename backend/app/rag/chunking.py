"""Découpage des documents en passages, avec métadonnées (case, indicateur, page)."""
from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from ..schema import CASE18_ORDER

MAX_CHARS = 2500   # un passage plus long est découpé en fenêtres
OVERLAP = 300


@dataclass
class Chunk:
    id: str
    document: str
    title: str
    edition: str
    case: str            # "7", "18", "general"…
    indicator: str       # "PBN", "STS"… (case 18) ou ""
    section: str
    page: int
    text: str

    def payload(self) -> dict:
        d = asdict(self)
        d.pop("id")
        return d


def _stable_id(*parts: str) -> str:
    """Identifiant stable : relancer l'ingestion met à jour au lieu de dupliquer."""
    return str(uuid.UUID(hashlib.md5("|".join(parts).encode()).hexdigest()))


def read_pdf(path: Path) -> list[tuple[int, str]]:
    import pymupdf
    with pymupdf.open(path) as doc:
        return [(i + 1, page.get_text()) for i, page in enumerate(doc)]


def _joined(pages: list[tuple[int, str]]) -> tuple[str, list[tuple[int, int]]]:
    text, offsets = "", []
    for num, t in pages:
        offsets.append((len(text), num))
        text += t + "\n"
    return text, offsets


def _page_at(offsets, pos: int) -> int:
    page = offsets[0][1]
    for start, num in offsets:
        if start > pos:
            break
        page = num
    return page


def _clean(t: str) -> str:
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def _windows(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    out, start = [], 0
    while start < len(text):
        end = min(len(text), start + MAX_CHARS)
        cut = text.rfind("\n", start + MAX_CHARS // 2, end) if end < len(text) else end
        end = cut if cut > start else end
        out.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - OVERLAP, start + 1)
    return out


def chunk_par_case(pages, doc: dict) -> list[Chunk]:
    text, offsets = _joined(pages)
    heads = list(re.finditer(r"^\s*CASE\s+(\d+)\s*:\s*(.*)$", text, re.M))
    # fin de la case 19 : début des sections « 3. Instructions sur la transmission… »
    end_m = re.search(r"^\s*3\.\s+Instructions sur la transmission", text[heads[-1].end():] if heads else "", re.M)
    end_all = heads[-1].end() + end_m.start() if heads and end_m else len(text)

    sections = []
    if heads:
        sections.append(("general", "Généralités", 0, heads[0].start()))
    for i, h in enumerate(heads):
        stop = heads[i + 1].start() if i + 1 < len(heads) else end_all
        sections.append((h.group(1), f"Case {h.group(1)} : {h.group(2).strip().title()}", h.start(), stop))

    ind_re = re.compile(rf"^\s*({'|'.join(sorted(CASE18_ORDER, key=len, reverse=True))})/", re.M)
    chunks: list[Chunk] = []
    for case, section, start, stop in sections:
        body = text[start:stop]
        parts = [("", 0, len(body))]
        if case == "18":
            marks = list(ind_re.finditer(body))
            if marks:
                parts = [("", 0, marks[0].start())] + [
                    (m.group(1), m.start(), marks[j + 1].start() if j + 1 < len(marks) else len(body))
                    for j, m in enumerate(marks)]
        # un indicateur cité en début de ligne dans le texte d'un autre (ex. « PBN/, selon… »)
        # ou répété pour un exemple est rattaché au passage précédent du même indicateur
        merged: list[list] = []
        seen: set[str] = set()
        for indicator, a, b in parts:
            if merged and (indicator == merged[-1][0] or indicator in seen):
                merged[-1][2] = b
            else:
                merged.append([indicator, a, b])
                seen.add(indicator)
        for j, (indicator, a, b) in enumerate(merged):
            piece = _clean(body[a:b])
            if len(piece) < 40:
                continue
            for k, win in enumerate(_windows(piece)):
                chunks.append(Chunk(
                    id=_stable_id(doc["id"], case, indicator, str(j), str(k)), document=doc["id"], title=doc["title"],
                    edition=str(doc.get("edition", "")), case=case, indicator=indicator,
                    section=section + (f" — {indicator}/" if indicator else ""),
                    page=_page_at(offsets, start + a), text=win))
    return chunks


def chunk_fenetre(pages, doc: dict) -> list[Chunk]:
    chunks = []
    for num, t in pages:
        for k, win in enumerate(_windows(_clean(t))):
            if len(win) >= 40:
                chunks.append(Chunk(id=_stable_id(doc["id"], str(num), str(k)), document=doc["id"],
                                    title=doc["title"], edition=str(doc.get("edition", "")), case="general",
                                    indicator="", section=f"Page {num}", page=num, text=win))
    return chunks


STRATEGIES = {"par_case": chunk_par_case, "fenetre": chunk_fenetre}


def chunk_document(doc: dict, base_dir: Path) -> list[Chunk]:
    pages = read_pdf(base_dir / doc["file"])
    return STRATEGIES[doc.get("chunking", "fenetre")](pages, doc)
