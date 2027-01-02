import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

TEMPLATES_DIR = Path(__file__).resolve().parent / "storage" / "templates"
PLACEHOLDER = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")


def keep_together(value):
    """Ставить нерозривні пробіли там, де рядок не має рватися: «м. Львів», «вул. Вигадана, 1», «1 року», «+380 00 000 00 01»."""
    if not isinstance(value, str) or value.startswith("UA"):  # IBAN, навпаки, ділиться на групи по чотири
        return value
    value = re.sub(r"(?<!\w)(м|с|смт|вул|просп|пр|бульв|бул|пл|пров|буд|кв|оф)\. (?=\w)", "\\1.\u00a0", value)
    value = re.sub(r"(?<=\d) (?=[\dа-яіїєґ])", "\u00a0", value)
    return re.sub(r", (?=\d{1,4}[а-яіїєґ]?(?:[,;]|$))", ",\u00a0", value)


class MissingFields(ValueError):
    """У шаблоні лишилися б незаповнені позначки."""

    def __init__(self, fields):
        super().__init__(", ".join(fields))
        self.fields = fields


def template_path(code: str) -> Path:
    return TEMPLATES_DIR / f"{code}.docx"


def iter_paragraphs(doc):
    """Усі абзаци: текст, таблиці (і вкладені), верхні та нижні колонтитули."""
    extra = [r.target_part for r in doc.part.rels.values() if r.reltype in (RT.HEADER, RT.FOOTER)]
    for part in [doc.part, *extra]:
        for p in part.element.iter(qn("w:p")):
            yield Paragraph(p, part)


def find_placeholders(doc) -> list[str]:
    """Назви полів із {{позначок}} малими літерами, у порядку появи, без повторів."""
    return list(dict.fromkeys(key.lower() for p in iter_paragraphs(doc) for key in PLACEHOLDER.findall(p.text)))


def outline(doc) -> list[dict]:
    """
    Текст документа для екрана: абзаци з номерами пунктів і рядки таблиць, на місці {{позначок}} назви полів.
    Верстку Word не повторює, показує зміст і місце кожного поля.
    """
    label = numbering(doc)

    def paragraph(p):
        parts = [{"field": part.lower()} if i % 2 else part for i, part in enumerate(PLACEHOLDER.split(p.text))]
        style, runs = p.style, [r for r in p.runs if r.text.strip()]
        align = p.alignment if p.alignment is not None else style.paragraph_format.alignment
        return {
            "number": label(p),
            "parts": [part for part in parts if part],
            "align": {WD_ALIGN_PARAGRAPH.CENTER: "center", WD_ALIGN_PARAGRAPH.RIGHT: "right", WD_ALIGN_PARAGRAPH.JUSTIFY: "justify"}.get(align, "left"),
            "bold": bool(runs) and all(r.bold or (r.bold is None and style.font.bold) for r in runs),
        }

    blocks = []
    for element in doc.element.body:
        if element.tag == qn("w:p"):
            blocks.append(paragraph(Paragraph(element, doc.part)))
        elif element.tag == qn("w:tbl"):
            blocks += [{"cells": [[paragraph(Paragraph(p, doc.part)) for p in cell.iter(qn("w:p"))] for cell in row.iter(qn("w:tc"))]}
                       for row in element.iter(qn("w:tr"))]
    return blocks


def numbering(doc):
    """Функція, що дає номер кожного наступного абзацу («1.2.»): у файлі записано лише правило нумерації."""
    try:
        root = doc.part.numbering_part.element
    except (KeyError, NotImplementedError):  # у файлі немає списків
        return lambda p: ""
    kinds = {n.get(qn("w:numId")): n.find(qn("w:abstractNumId")).get(qn("w:val")) for n in root.iter(qn("w:num"))}
    levels = {}
    for kind in root.iter(qn("w:abstractNum")):
        for level in kind.iter(qn("w:lvl")):
            start, form, text = (level.find(qn(f"w:{tag}")) for tag in ("start", "numFmt", "lvlText"))
            levels[kind.get(qn("w:abstractNumId")), int(level.get(qn("w:ilvl")))] = (
                int(start.get(qn("w:val"))) if start is not None else 1,
                form.get(qn("w:val")) if form is not None else "decimal", text.get(qn("w:val")) if text is not None else "")
    counters = {}

    def label(p):
        num = p._p.find(f".//{qn('w:numPr')}")
        num_id = num.find(qn("w:numId")) if num is not None else None
        kind = kinds.get(num_id.get(qn("w:val"))) if num_id is not None else None
        depth = num.find(qn("w:ilvl")) if kind else None
        depth = int(depth.get(qn("w:val"))) if depth is not None else 0
        if (kind, depth) not in levels:
            return ""
        start, form, text = levels[kind, depth]
        if form != "decimal":  # ponytail: літери й римські цифри показуємо рискою, додати, коли з'явиться такий шаблон
            return "–" if form != "none" else ""
        count = counters.setdefault(kind, {})
        count[depth] = count.get(depth, start - 1) + 1
        for deeper in [d for d in count if d > depth]:
            del count[deeper]
        return re.sub(r"%(\d)", lambda m: str(count.get(int(m[1]) - 1, 1)), text)

    return label


def generate_contract_docx(template_path, answers: dict, output):
    """Заповнює шаблон і зберігає його в output (шлях або файловий об'єкт)."""
    doc = Document(template_path)
    answers = {key.lower(): str(value) for key, value in answers.items() if value is not None}
    missing = [key for key in find_placeholders(doc) if not answers.get(key, "").strip()]
    if missing:
        raise MissingFields(missing)

    for paragraph in iter_paragraphs(doc):
        fill_paragraph(paragraph, answers)

    # У готовому договорі не має бути імені того, хто готував шаблон.
    doc.core_properties.author = doc.core_properties.last_modified_by = ""
    doc.save(output)


def fill_paragraph(paragraph, answers):
    """
    Замінює позначки, не чіпаючи форматування решти абзацу.
    Word часто ділить {{позначку}} на кілька фрагментів (run), тому значення пишемо
    в той, де вона починається, а з наступних прибираємо лише її залишок.
    """
    runs = paragraph.runs
    text = "".join(run.text for run in runs)
    for match in reversed(list(PLACEHOLDER.finditer(text))):
        value, position = answers[match[1].lower()], 0
        for run in runs:
            old, start = run.text, position
            position += len(old)
            left, right = max(match.start(), start), min(match.end(), position)
            if left < right:
                run.text = old[:left - start] + value + old[right - start:]
                value = ""
