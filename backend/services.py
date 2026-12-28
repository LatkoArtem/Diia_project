import re
from pathlib import Path

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

TEMPLATES_DIR = Path(__file__).resolve().parent / "storage" / "templates"
PLACEHOLDER = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")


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
