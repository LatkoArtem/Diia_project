from typing import Dict, List

# Групи полів для кожного шаблону. example: вигадана відповідь для демо-режиму й тестів
FIELD_GROUPS: Dict[str, List[Dict]] = {
    "nadannya_poslug": [
        {
            "id": "basic_info",
            "prompt": "Спочатку кілька базових речей: у якому місті укладається договір, яка назва приватного підприємства замовника і дата укладення?",
            "fields": ["city", "enterprise", "date"],
            "example": "Львів, «Вигадана Ромашка», 15.01.2027"
        },
        {
            "id": "names",
            "prompt": "Чудово! Тепер мені потрібні повні імена: ПІБ директора замовника в родовому відмінку (кого?) та ПІБ виконавця в називному (хто?).",
            "fields": ["full_name_customer", "full_name_performer"],
            "example": "Іваненка Івана Івановича, Петренко Петро Петрович"
        },
        {
            "id": "phones",
            "prompt": "Добре. Тепер телефони: номер телефону замовника і номер телефону виконавця.",
            "fields": ["customer_phone_number", "performer_phone_number"],
            "example": "+380 00 000 00 01, +380 00 000 00 02"
        },
        {
            "id": "company_ids",
            "prompt": "Далі мені потрібні коди ЄДРПОУ замовника та виконавця.",
            "fields": ["customer_edrpou", "performer_edrpou"],
            "example": "00000001, 00000002"
        },
        {
            "id": "banking",
            "prompt": "Тепер банківські реквізити: IBAN замовника та IBAN виконавця.",
            "fields": ["customer_iban", "performer_iban"],
            "example": "UA000000000000000000000000001, UA000000000000000000000000002"
        },
        {
            "id": "addresses",
            "prompt": "Майже все! Мені потрібні поштові адреси замовника та виконавця.",
            "fields": ["customer_postal_address_and_zip_code", "performer_postal_address_and_zip_code"],
            "example": "00001, м. Львів, вул. Вигадана, 1; 00002, м. Львів, вул. Вигадана, 2"
        },
        {
            "id": "terms",
            "prompt": "І останнє — умови договору: до якого числа місяця підписується акт, скільки днів на перерахування грошей, та на який строк укладається договір?",
            "fields": ["date_act_signed", "money_transfer_deadline", "contract_validity_period"],
            "example": "до 10 числа, 5 днів, 1 рік"
        }
    ]
}

def get_field_groups(template_code: str, json_schema: Dict | None = None) -> List[Dict]:
    """
    Групи полів шаблону. Якщо для шаблону їх не описано вище, кожне поле питаємо
    окремо: запитання готує templates_importer під час імпорту файлу.
    """
    return FIELD_GROUPS.get(template_code) or [
        {"id": key, "prompt": f"{slot['question']}.", "fields": [key]}
        for key, slot in (json_schema or {}).items()
    ]

def get_all_required_fields(template_code: str, json_schema: Dict | None = None) -> List[str]:
    """Повертає список всіх полів для шаблону"""
    return [field for group in get_field_groups(template_code, json_schema) for field in group["fields"]]
