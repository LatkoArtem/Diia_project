import logging

from docx import Document
from sqlalchemy.orm.attributes import flag_modified

import field_groups
import llm
import models
import services

logger = logging.getLogger("uvicorn")

# Тут ви прописуєте, як називати кожен файл для користувача
TEMPLATE_NAMES = {
    "nadannya_poslug": "Договір надання послуг (ФОП)",
    "nda": "Угода про нерозголошення (NDA)",
    "rent_apartment": "Договір оренди квартири",
    # Додавайте нові файли сюди
}

def ask_llm_about_slot(key: str) -> dict:
    """
    Бере системний КЛЮЧ, очищує його перед LLM, і генерує
    ідеальне запитання для користувача. Без моделі запитання просте: "Введіть <назва поля>".
    """
    processed_key = key.replace("_", " ").title()

    prompt = f"""
Ти — помічник-лінгвіст. Твоє завдання — перетворити англійську фразу (PHRASE) на граматично бездоганне запитання для користувача українською мовою.

--- СУВОРІ ПРАВИЛА ---
1. Мова: Українська.
2. Граматика: Завжди використовуй правильні відмінки (напр., "Director Full Name" -> "Введіть повне ім'я директора").
3. Початок: Завжди починай з дієслова з великої літери ("Введіть", "Вкажіть").
4. Кінець: НІКОЛИ не став крапку чи знак питання в кінці.
5. Формат: Тільки JSON з одним ключем "question".

--- ІДЕАЛЬНІ ПРИКЛАДИ ---
PHRASE: "Director Full Name"
JSON: {{"question": "Введіть повне ім'я директора"}}

PHRASE: "Customer Iban"
JSON: {{"question": "Вкажіть поточний рахунок замовника"}}

PHRASE: "Contract Date"
JSON: {{"question": "Вкажіть дату укладання договору"}}

PHRASE: "Payment Amount"
JSON: {{"question": "Вкажіть суму платежу"}}

--- ТВОЄ ЗАВДАННЯ ---
Дотримуючись усіх правил, створи JSON для цієї фрази:
PHRASE: "{processed_key}"
JSON:
"""
    if llm.is_configured():
        try:
            question = llm.ask_json([{"role": "user", "content": prompt}], temperature=0.1).get("question")
            if question:
                return {"question": str(question)}
        except Exception as e:
            logger.warning("Запитання для поля %s не згенеровано: %s", key, type(e).__name__)

    return {"question": f"Введіть {processed_key.lower()}"}

def run_auto_import(db):
    """Під час кожного старту узгоджує базу з .docx у папці шаблонів: додає нові файли й оновлює поля змінених"""
    for path in sorted(services.TEMPLATES_DIR.glob("*.docx")):
        if path.name.startswith("~$"):
            continue
        try:
            import_template(db, path)
        except Exception:  # один зіпсований файл не має зупиняти решту
            db.rollback()
            logger.exception("Не вдалося прочитати шаблон %s", path.name)

def import_template(db, path):
    code = path.stem  # код шаблону = назва файлу без .docx
    template = db.query(models.ContractTemplate).filter_by(code=code).first()
    known = template.json_schema if template else {}
    described = field_groups.get_all_required_fields(code)  # для цих полів запитання написано вручну
    json_schema = {
        key: known.get(key) or ask_llm_about_slot(key)
        for key in services.find_placeholders(Document(path)) if key not in described
    }
    if not template:
        name = TEMPLATE_NAMES.get(code, code.replace("_", " ").title())
        db.add(models.ContractTemplate(name=name, code=code, json_schema=json_schema))
        logger.info("Додано шаблон %s", path.name)
    elif list(known) != list(json_schema):
        template.json_schema = json_schema
        flag_modified(template, "json_schema")  # без цього зміну самого порядку полів не буде записано
        logger.info("Оновлено поля шаблону %s", path.name)
    db.commit()
