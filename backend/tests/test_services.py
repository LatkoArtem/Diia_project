import io

import pytest
from docx import Document
from docx.oxml.ns import qn

import field_groups
import services

TEMPLATE = services.TEMPLATES_DIR / "nadannya_poslug.docx"
FIELDS = field_groups.get_all_required_fields("nadannya_poslug")
ANSWERS = {field: f"<{field}>" for field in FIELDS}


def build(template, answers):
    out = io.BytesIO()
    services.generate_contract_docx(template, answers, out)
    return Document(out)


def text_of(doc):
    return "\n".join(p.text for p in services.iter_paragraphs(doc))


def test_template_and_dialogue_ask_for_the_same_fields():
    assert sorted(services.find_placeholders(Document(TEMPLATE))) == sorted(FIELDS)


def test_every_field_gets_into_the_document():
    text = text_of(build(TEMPLATE, ANSWERS))
    assert [f for f in FIELDS if f"<{f}>" not in text] == []
    assert "{{" not in text and "}}" not in text


def formatted_letters(doc):
    return [(c, bool(r.bold), r.font.size, r.font.name) for p in services.iter_paragraphs(doc) for r in p.runs for c in r.text]


def test_text_outside_placeholders_keeps_its_formatting():
    before = formatted_letters(Document(TEMPLATE))
    text = "".join(c[0] for c in before)
    placeholders = {i for m in services.PLACEHOLDER.finditer(text) for i in range(*m.span())}
    marker = "\u2063"  # невидимий символ, якого в шаблоні немає
    after = formatted_letters(build(TEMPLATE, {f: marker for f in FIELDS}))
    assert [c for c in after if c[0] != marker] == [c for i, c in enumerate(before) if i not in placeholders]


def test_bold_label_does_not_make_the_whole_paragraph_bold():
    doc = build(TEMPLATE, ANSWERS)
    paragraph = next(p for p in doc.paragraphs if "<full_name_performer>" in p.text)
    bold = {run.text: bool(run.bold) for run in paragraph.runs if run.text}
    assert bold.pop("Виконавець ") is True
    assert bold["<full_name_performer>"] is False and not any(bold.values())


def test_missing_answers_stop_generation():
    answers = dict(ANSWERS, city=" ")
    del answers["performer_iban"]
    with pytest.raises(services.MissingFields) as error:
        build(TEMPLATE, answers)
    assert error.value.fields == ["city", "performer_iban"]


def test_placeholders_in_tables_headers_and_upper_case(tmp_path):
    doc = Document()
    doc.add_paragraph("A {{ DIRECTOR_NAME }} і ще раз {{director_name}}")
    inner = doc.add_table(1, 1).cell(0, 0).add_table(1, 1)
    inner.cell(0, 0).text = "{{sum}}"
    doc.sections[0].header.paragraphs[0].text = "{{city}}"
    path = tmp_path / "own.docx"
    doc.save(path)
    assert sorted(services.find_placeholders(Document(path))) == ["city", "director_name", "sum"]
    text = text_of(build(path, {"director_name": "Б", "sum": 5, "city": "Львів"}))
    assert "A Б і ще раз Б" in text and "5" in text and "Львів" in text and "{{" not in text


def test_document_does_not_carry_traces_of_the_template_author():
    for doc in (Document(TEMPLATE), build(TEMPLATE, ANSWERS)):
        assert (doc.core_properties.author, doc.core_properties.last_modified_by) == ("", "")
        app = next(part for part in doc.part.package.iter_parts() if part.partname == "/docProps/app.xml")
        assert b"<Company>" not in app.blob


def test_author_of_an_own_template_is_not_named_in_the_document(tmp_path):
    doc = Document()
    doc.core_properties.author = doc.core_properties.last_modified_by = "Автор"
    doc.save(tmp_path / "own.docx")
    props = build(tmp_path / "own.docx", {}).core_properties
    assert (props.author, props.last_modified_by) == ("", "")


def test_outline_shows_the_text_and_the_place_of_every_field():
    blocks = services.outline(Document(TEMPLATE))
    paragraphs = [p for b in blocks for p in ([p for cell in b["cells"] for p in cell] if "cells" in b else [b])]
    text = lambda p: "".join(part if isinstance(part, str) else "{{%s}}" % part["field"] for part in p["parts"])  # noqa: E731
    in_file = [p.text for p in services.iter_paragraphs(Document(TEMPLATE)) if p.part.partname == "/word/document.xml"]
    assert [text(p) for p in paragraphs] == in_file
    assert {part["field"] for p in paragraphs for part in p["parts"] if isinstance(part, dict)} == set(FIELDS)
    numbers = {text(p)[:20]: p["number"] for p in paragraphs}
    assert numbers["Предмет договору"] == "1." and numbers["Обов’язки Замовника:"] == "3.2."
    assert numbers["підготовку та аналіз"] == "1.2.1." and numbers["Реквізити Сторін"] == "7."
    align = {text(p)[:20]: p["align"] for p in paragraphs}
    assert (align["Предмет договору"], align["підготовку та аналіз"], align["{{date}}"], align["ЄДРПОУ: {{customer_ed"[:20]]) == ("center", "justify", "right", "left")


def test_template_has_no_known_language_mistakes():
    text = "\n".join(p.text for p in services.iter_paragraphs(Document(TEMPLATE)))
    for mistake in ("акту", "документу", "одностороннім", "не винуват", "наступн", "даного Договору", "сторони керуються", "замовника"):
        assert mistake not in text.replace("місяця, наступного за календарним", ""), mistake
    assert "{{money_transfer_deadline}} з моменту" in text  # «день» чи «днів» залежить від числа


def test_outline_of_a_file_without_lists(tmp_path):
    doc = Document()
    doc.add_paragraph("Я, {{NAME}}")
    block = services.outline(doc)[-1]
    assert block["parts"] == ["Я, ", {"field": "name"}] and block["number"] == ""


def test_template_is_laid_out_like_an_official_document():
    doc = Document(TEMPLATE)
    assert [(round(s.left_margin.cm, 1), round(s.right_margin.cm, 1), round(s.top_margin.cm, 1)) for s in doc.sections] == [(3.0, 1.5, 2.0)]
    texts = [p.text for p in services.iter_paragraphs(doc)]
    assert not [t for t in texts if "  " in t or "\t\t" in t]  # відступи роблять стилі, а не пробіли й табуляції
    assert [t for t in texts[:-2] if not t.strip()] == []
    footer = doc.sections[0].footer.paragraphs[0]
    assert "PAGE" in footer._p.xml  # номер сторінки рахує Word, він не надрукований
    languages = {e.get(qn("w:val")) for root in (doc.element, doc.styles.element) for e in root.iter(qn("w:lang"))}
    assert languages <= {"uk-UA", None}  # інакше Word підкреслить українські слова
