"""
Демо-режим без мовної моделі: значення з відповіді витягують прості правила.
Правила навмисно обережні: якщо незрозуміло, чиї це дані, краще перепитати, ніж
переплутати сторони договору. Вільну розмову демо не підтримує.
"""
import re

import field_metadata

MONTHS = "січ|лют|бер|кві|тра|чер|лип|сер|вер|жов|лис|гру"
DATE = rf"\d{{1,2}}[./-]\d{{1,2}}[./-]\d{{4}}|\d{{1,2}}\s+(?:{MONTHS})[а-яіїєґ]*\s+\d{{4}}(?:\s+року|\s*р\.)?"
PERIOD = r"(?:\d+|один|одного|два|двох|три|трьох)\s*(?:рок\w*|рік|місяц\w*)"
GENITIVE = {"рік": "року", "роки": "років", "місяць": "місяця", "місяці": "місяців", "один": "одного", "два": "двох", "три": "трьох"}
PARTY = r"\b(?:замовни|виконав)\w*"

# Поля обох сторін. Для кодів, телефонів і IBAN навмисно ловимо й значення хибної
# довжини: тоді користувач побачить пояснення від validation.py.
PARTY_PATTERNS = {
    "phone_number": r"(?<![\d+])(?:\+?38)?[\s(-]*0(?:[\s()-]*\d){9}(?!\d)|(?<!\d)\d{5,9}(?!\d)",
    "edrpou": r"(?<!\d)\d{6,12}(?!\d)",
    "iban": r"\bUA(?:\s?\d)+",
}

# За цими словами в режимі перевірки впізнаємо поле, яке треба змінити. Порядок важливий.
KEYWORDS = [
    (r"єдрпоу|іпн|\bкод", "edrpou"),
    (r"iban|рахун", "iban"),
    (r"телефон|номер", "phone_number"),
    (r"адрес|індекс", "postal_address_and_zip_code"),
    (r"\bпіб\b|прізвищ|\bім['’ʼ]", "full_name"),
    (r"\bміст", "city"),
    (r"підприємств|компан|\bназв", "enterprise"),
    (r"\bакт|\bчисл", "date_act_signed"),
    (r"оплат|переказ|перерахув", "money_transfer_deadline"),
    (r"строк|термін", "contract_validity_period"),
    (r"\bдат", "date"),
]
CONFIRM = r"генеруй|\bок\b|\bok\b|\bтак\b|вірно|правильно|підтверджую|згоден|згодна"
REFUSE = r"\bне\b|\bні\b|змін|замін|виправ|помил"
FILLER = r"^(?:(?:піб|поштова|адреса|назва|підприємство|місто|дата|це|та|і|й|а)(?!\w)|[\s:—–.-])+"


def _clean(text):
    text = re.sub(FILLER, "", text.strip(" ,;:—–-"), flags=re.I)
    return re.sub(r"[\s,;—–-]+(?:та|і|й|а|піб|(?:поштова\s+)?адреса)?$", "", text, flags=re.I)


def _party(text):
    return "customer" if text.lower().startswith(("customer", "замовни")) or text.endswith("_customer") else "performer"


def _split(kind, text):
    """Ділить відповідь на значення двох сторін."""
    if kind in PARTY_PATTERNS:
        return [m[0].strip() for m in re.finditer(PARTY_PATTERNS[kind], text, re.I)]
    text = re.sub(PARTY, ";", text, flags=re.I)
    if kind == "full_name":
        parts = [_clean(p) for p in re.split(r"[;,\n]|\s(?:та|і|й)\s", text)]
        return [p for p in parts if " " in p] or [p for p in parts if p]
    parts = [p for p in map(_clean, re.split(r"[;\n]", text)) if p]
    if len(parts) == 1:  # без крапки з комою ділимо перед поштовим індексом
        parts = [p for p in map(_clean, re.split(r"(?<!\d)(?=\d{5}(?!\d))", text)) if p]
    return parts


def _extract_parties(kind, text, fields, filled):
    values = _split(kind, text)
    labels = [_party(m[0]) for m in re.finditer(PARTY, text, re.I)]
    if labels:
        by_party = {_party(f): f for f in fields}
        if len(labels) != len(values) or len(set(labels)) != len(labels) or not set(labels) <= set(by_party):
            return {}
        return {by_party[label]: value for label, value in zip(labels, values)}
    targets = [f for f in fields if f not in filled]
    if len(values) == len(fields):
        targets = fields
    return dict(zip(targets, values)) if len(values) <= len(targets) else {}


def extract(text: str, fields: list[str], filled=()) -> dict:
    """Значення для полів fields, які вдалося впевнено знайти в тексті."""
    for _, kind in KEYWORDS:
        if fields and all(kind in f and re.search("customer|performer", f) for f in fields):
            return _extract_parties(kind, text, fields, filled)
    if len(fields) == 1 and fields[0] not in field_metadata.FIELD_METADATA:
        return {fields[0]: text.strip()}  # поле власного шаблону: одне запитання, одна відповідь

    found, rest = {}, text

    def take(field, pattern):
        nonlocal rest
        if field in fields and field not in found and (m := re.search(pattern, rest, re.I)):
            found[field] = next((g for g in m.groups() if g), m[0]).strip()
            rest = rest[:m.start()] + ";" + rest[m.end():]

    take("date", DATE)
    take("enterprise", r"[«„“\"](.+?)[»”“\"]|(?<!\w)'(.+?)'(?!\w)")
    take("enterprise", r"(?:підприємств\w*|\bПП|\bТОВ)\s+([^,;\n]+)")
    take("city", r"(?:\bм\.|\bміст[оаі]\b)\s*([^,;\n]+)")
    take("contract_validity_period", PERIOD)
    take("money_transfer_deadline", r"(\d+)\s*(?:\w+\s+)?(?:дн|ден)\w*")
    take("date_act_signed", r"(\d+)\D{0,4}\s*числ\w*")
    take("date_act_signed", r"\d+")
    take("money_transfer_deadline", r"\d+")

    words = [w for w in map(_clean, re.split(r"[;,\n]", rest)) if w]
    for field in ("city", "enterprise"):
        if field in fields and field not in found and field not in filled and words:
            found[field] = words.pop(0)

    if period := found.get("contract_validity_period"):
        found["contract_validity_period"] = re.sub(r"[а-яіїєґ]+", lambda m: GENITIVE.get(m[0].lower(), m[0]), period)
    return found


def _ask_again(fields):
    examples = "; ".join(field_metadata.FIELD_METADATA.get(f, {}).get("example", f) for f in fields)
    return {"action": "chat", "message": f"Не вдалося розпізнати відповідь: демо-режим розуміє лише прості формулювання. "
                                         f"Наприклад: {examples}"}


def collect(text: str, fields: list[str], filled) -> dict:
    found = {} if "?" in text else extract(text, fields, filled)
    return {"action": "extract", "fields": found} if found else _ask_again(fields)


def review(text: str, all_fields: list[str]) -> dict:
    """Фінальна перевірка: підтвердження або зміна одного поля."""
    kind = next((kind for pattern, kind in KEYWORDS if re.search(pattern, text, re.I)), None)
    fields = [f for f in all_fields if kind and (f == kind or (kind != "date" and kind in f))]
    if not fields:
        if re.search(CONFIRM, text, re.I) and not re.search(REFUSE, text, re.I):
            return {"action": "generate", "message": "Чудово! Генерую документ..."}
        return {"action": "chat", "message": "Напишіть «Генеруй» або вкажіть, що змінити. Наприклад: "
                                             "«Зміни місто на Одеса» або «Телефон замовника +380 00 000 00 03»."}
    if len(fields) > 1:
        labels = {_party(m[0]) for m in re.finditer(PARTY, text, re.I)}
        fields = [f for f in fields if _party(f) in labels]
        if len(fields) != 1:
            return {"action": "chat", "message": "Уточніть, будь ласка: дані замовника чи виконавця?"}

    value = re.split(r"\sна\s", text, maxsplit=1)[-1]
    if value == text:  # без «на»: прибираємо дієслово й назву поля
        value = re.sub(r"^\s*(?:змін|замін|виправ|онов|постав)\w*\s+", "", text, flags=re.I)
        value = re.sub(PARTY, "", value, flags=re.I)
    found = extract(value, fields)
    if not found:
        return _ask_again(fields)
    label = field_metadata.FIELD_METADATA[fields[0]]["description"]
    return {"action": "update", "fields": found, "message": f"Змінюю: {label}."}
