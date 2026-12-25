import logging

from docx import Document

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
    """Додає в базу кожен новий .docx із папки шаблонів"""
    for path in sorted(services.TEMPLATES_DIR.glob("*.docx")):
        code = path.stem  # код шаблону = назва файлу без .docx
        if path.name.startswith("~$") or db.query(models.ContractTemplate).filter_by(code=code).first():
            continue

        # Для шаблонів із field_groups.py запитання вже написано вручну
        json_schema = {} if code in field_groups.FIELD_GROUPS else {
            key: ask_llm_about_slot(key) for key in services.find_placeholders(Document(path))
        }
        db.add(models.ContractTemplate(
            name=TEMPLATE_NAMES.get(code, code.replace("_", " ").title()),
            code=code,
            json_schema=json_schema,
        ))
        db.commit()
        logger.info("Додано шаблон %s", path.name)
