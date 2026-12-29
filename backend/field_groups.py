from typing import Dict, List

import field_metadata

# Групи полів для кожного шаблону. title: рядок у переліку запитань на початку розмови. example: вигадані відповіді для демо-режиму й тестів, по одній на поле
FIELD_GROUPS: Dict[str, List[Dict]] = {
    "nadannya_poslug": [
        {
            "id": "basic_info",
            "title": {"uk": "Місто, підприємство, дата", "en": "City, company, date"},
            "prompt": {
                "uk": "Спочатку кілька базових речей: у якому місті укладається договір, яка назва приватного підприємства замовника і дата укладення?",
                "en": "Let's start with the basics: the city where the contract is signed, the name of the customer's company, and the date. The contract is in Ukrainian, so write names and addresses in Ukrainian letters.",
            },
            "fields": ["city", "enterprise", "date"],
            "example": ["Львів", "«Вигадана Ромашка»", "15.01.2027"]
        },
        {
            "id": "names",
            "title": {"uk": "Імена сторін", "en": "Names of both sides"},
            "prompt": {
                "uk": "Тепер повні імена: ПІБ директора замовника в родовому відмінку (кого?) та ПІБ виконавця в називному (хто?).",
                "en": "Now the full names: the customer's director in the genitive case, and the contractor in the nominative.",
            },
            "fields": ["full_name_customer", "full_name_performer"],
            "example": ["Іваненка Івана Івановича", "Петренко Петро Петрович"]
        },
        {
            "id": "phones",
            "title": {"uk": "Телефони", "en": "Phone numbers"},
            "prompt": {
                "uk": "Тепер телефони: номер телефону замовника і номер телефону виконавця.",
                "en": "Next, the phone numbers of the customer and the contractor.",
            },
            "fields": ["customer_phone_number", "performer_phone_number"],
            "example": ["+380 00 000 00 01", "+380 00 000 00 02"]
        },
        {
            "id": "company_ids",
            "title": {"uk": "Коди ЄДРПОУ", "en": "Company codes"},
            "prompt": {
                "uk": "Далі коди ЄДРПОУ замовника та виконавця.",
                "en": "Now the company codes (ЄДРПОУ) of the customer and the contractor.",
            },
            "fields": ["customer_edrpou", "performer_edrpou"],
            "example": ["00000001", "00000002"]
        },
        {
            "id": "banking",
            "title": {"uk": "Рахунки IBAN", "en": "IBANs"},
            "prompt": {
                "uk": "Тепер банківські реквізити: IBAN замовника та IBAN виконавця.",
                "en": "Now the bank details: the IBAN of the customer and the IBAN of the contractor.",
            },
            "fields": ["customer_iban", "performer_iban"],
            "example": ["UA000000000000000000000000001", "UA000000000000000000000000002"]
        },
        {
            "id": "addresses",
            "title": {"uk": "Поштові адреси", "en": "Postal addresses"},
            "prompt": {
                "uk": "Майже все. Поштові адреси замовника та виконавця.",
                "en": "Almost done. The postal addresses of the customer and the contractor.",
            },
            "fields": ["customer_postal_address_and_zip_code", "performer_postal_address_and_zip_code"],
            "example": ["00001, м. Львів, вул. Вигадана, 1", "00002, м. Львів, вул. Вигадана, 2"]
        },
        {
            "id": "terms",
            "title": {"uk": "Строки й оплата", "en": "Payment and period"},
            "prompt": {
                "uk": "І останнє, умови договору: до якого числа місяця підписується акт, скільки днів на перерахування грошей, та на який строк укладається договір?",
                "en": "Last, the terms: the day of the month when the act is signed, the number of days to pay, and how long the contract lasts.",
            },
            "fields": ["date_act_signed", "money_transfer_deadline", "contract_validity_period"],
            "example": ["до 10 числа", "5 днів", "1 рік"]
        }
    ]
}

def get_field_groups(template_code: str, json_schema: Dict | None = None) -> List[Dict]:
    """
    Групи полів шаблону. Кожне поле, не описане вище, питаємо окремо: запитання
    готує templates_importer під час імпорту файлу.
    """
    return FIELD_GROUPS.get(template_code, []) + [
        {"id": key, "title": field_metadata.get_title(key), "prompt": {"uk": f"{slot['question']}.", "en": f"Enter {key.replace('_', ' ')}."}, "fields": [key]}
        for key, slot in (json_schema or {}).items()
    ]

def get_all_required_fields(template_code: str, json_schema: Dict | None = None) -> List[str]:
    """Повертає список всіх полів для шаблону"""
    return [field for group in get_field_groups(template_code, json_schema) for field in group["fields"]]
