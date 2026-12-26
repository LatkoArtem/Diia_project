"""
Демо-режим без мовної моделі: значення з відповіді витягують прості правила.
Правила навмисно обережні: якщо незрозуміло, чиї це дані, краще перепитати, ніж
переплутати сторони договору. Вільну розмову демо не підтримує.
"""
import re

from field_metadata import FIELD_METADATA
from validation import MONTHS

# Дату теж ловимо із зайвими цифрами, а не обрізаємо до схожої на правильну
DATE = rf"\d+[./-]\d+[./-]\d{{4,}}|\d+\s+(?:{'|'.join(MONTHS)})[а-яіїєґ]*\s+\d{{4,}}(?:\s+року|\s*р\.)?"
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
CHANGE = r"\b(?:змін|замін|виправ|онов|постав)\w*"
REFUSE = r"\bне\b|\bні\b|змін|замін|виправ|помил"
FILLER = r"^(?:(?:піб|поштова|адреса|назва|підприємство|місто|дата|це|та|і|й|а)(?!\w)|[\s:—–.-])+"


def _clean(text):
    text = re.sub(FILLER, "", text.strip(" ,;:—–-"), flags=re.I)
    return re.sub(r"[\s,;—–-]+(?:та|і|й|а|піб|(?:поштова\s+)?адреса)?$", "", text, flags=re.I)


def _party(text):
    """Про чиї дані слово або назва поля: customer, performer чи None, якщо сторони не названо."""
    named = re.search(r"(customer|замовни)|performer|виконав", text, re.I)
    return named and ("customer" if named[1] else "performer")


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
    if len(fields) == 1 and fields[0] not in FIELD_METADATA:
        return {fields[0]: text.strip()}  # поле власного шаблону: одне запитання, одна відповідь
    for _, kind in KEYWORDS:
        if fields and all(kind in f and _party(f) for f in fields):
            return _extract_parties(kind, text, fields, filled)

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
    examples = "; ".join(FIELD_METADATA[f]["example"] for f in fields if f in FIELD_METADATA)
    return {"action": "chat", "message": "Не вдалося розпізнати відповідь: демо-режим розуміє лише прості формулювання. "
                                         + (f"Наприклад: {examples}" if examples else "Напишіть лише значення, без запитань.")}


def collect(text: str, fields: list[str], filled) -> dict:
    found = {} if "?" in text else extract(text, fields, filled)
    return {"action": "extract", "fields": found} if found else _ask_again(fields)


def _review_help(all_fields):
    if set(all_fields) == set(FIELD_METADATA):
        how = "вкажіть, що змінити. Наприклад: «Зміни дату на 20 січня 2027 року» або «Телефон замовника +380 00 000 00 03»."
    else:  # у власному шаблоні поля відомі лише за назвами
        how = "«Зміни <назва поля> на <нове значення>». Назви полів: " + ", ".join(f.replace("_", " ") for f in all_fields) + "."
    return {"action": "chat", "message": f"Напишіть «Генеруй» або {how}"}


def _named_field(text, all_fields):
    """
    Поле, назване так, як у шаблоні («total_sum» або «total sum»), і значення після назви.
    Якщо підходить кілька, беремо назву, що починається раніше, а з них найдовшу.
    """
    names = {f: r"[\s_]+".join(map(re.escape, re.split(r"[\s_]+", f))) for f in all_fields}
    matches = [(m.start(), -m.end(), f) for f, name in names.items() if (m := re.search(rf"(?<!\w){name}(?!\w)", text, re.I))]
    if not matches:
        return None, None
    start, end, field = min(matches)
    before, after = text[:start], text[-end:]
    if re.search(r"\sна\s", before):  # це вже частина нового значення іншого поля
        return None, None
    # «Зміни sum з 500 на 700» або коротко: «sum 700», «sum: 700»
    skipped = r"[^:]*?" if re.search(CHANGE, before, re.I) else ""
    return field, re.match(rf"(?:{skipped}\s+на(?:\s|$)|[\s:=—–-]*)(.*)", after, re.I | re.S)[1].strip()


def review(text: str, all_fields: list[str]) -> dict:
    """Фінальна перевірка: підтвердження або зміна одного поля."""
    if "?" in text:
        return _review_help(all_fields)
    field, value = _named_field(text, all_fields)
    if not field:
        # За українськими словами впізнаємо лише поля, описані у FIELD_METADATA. Чуже поле
        # з власного шаблону вгадувати не можна: «ПІБ» може бути ім'ям будь-якої зі сторін.
        kind = next((kind for pattern, kind in KEYWORDS if re.search(pattern, text, re.I)), None)
        parties = {_party(m[0]) for m in re.finditer(PARTY, text, re.I)}
        fields = [f for f in all_fields if kind and f in FIELD_METADATA and (f == kind or (kind != "date" and kind in f))
                  and (not parties or _party(f) in parties | {None})]
        if not kind and re.search(CONFIRM, text, re.I) and not re.search(REFUSE, text, re.I):
            return {"action": "generate", "message": "Чудово! Генерую документ..."}
        if not fields:
            return _review_help(all_fields)
        if len(fields) > 1:
            return {"action": "chat", "message": "Уточніть, будь ласка: дані замовника чи виконавця?"}

        field, value = fields[0], re.split(r"\sна\s", text, maxsplit=1)[-1]
        if value == text:  # без «на»: прибираємо дієслово й назву поля
            value = re.sub(rf"^\s*{CHANGE}\s+", "", text, flags=re.I)
            value = re.sub(PARTY, "", value, flags=re.I)

    if not value:
        return _review_help(all_fields)
    found = extract(value, [field])
    if not found:
        return _ask_again([field])
    label = FIELD_METADATA[field]["description"] if field in FIELD_METADATA else field.replace("_", " ")
    return {"action": "update", "fields": found, "message": f"Змінюю: {label}."}
