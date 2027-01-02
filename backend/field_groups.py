from typing import Dict, List

import field_metadata

# Групи полів для кожного шаблону. title: рядок у переліку запитань на початку розмови. example: вигадані відповіді для демо-режиму й тестів, по одній на поле
FIELD_GROUPS: Dict[str, List[Dict]] = {
    "nadannya_poslug": [
        {
            "id": "basic_info",
            "title": {"uk": "Місто, підприємство, дата", "en": "City, company, date"},
            "prompt": {
                "uk": "Почнімо з основного. Яке місто й яку дату поставити в договорі? І як називається приватне підприємство замовника?",
                "en": "Let’s start with the basics. Which city and date should the contract have, and what is the name of the customer’s private enterprise? The contract is in Ukrainian, so write names and addresses in Ukrainian letters.",
            },
            "fields": ["city", "enterprise", "date"],
            "example": ["Львів", "«Вигадана Ромашка»", "15.01.2027"]
        },
        {
            "id": "names",
            "title": {"uk": "Імена сторін", "en": "Names of both sides"},
            "prompt": {
                "uk": "Як звати директора замовника? Ім’я стане після слів «в особі директора…», тому потрібен родовий відмінок. А як звати виконавця? Тут відмінок називний.",
                "en": "What is the full name of the customer’s director? It follows the words «в особі директора…», so it needs the genitive case. And the full name of the contractor? That one stays in the nominative.",
            },
            "fields": ["full_name_customer", "full_name_performer"],
            "example": ["Іваненка Івана Івановича", "Петренко Петро Петрович"]
        },
        {
            "id": "phones",
            "title": {"uk": "Телефони", "en": "Phone numbers"},
            "prompt": {
                "uk": "За якими телефонами зв’язатися зі сторонами? Спершу номер замовника, потім виконавця.",
                "en": "What are the phone numbers? First the customer’s, then the contractor’s.",
            },
            "fields": ["customer_phone_number", "performer_phone_number"],
            "example": ["+380 00 000 00 01", "+380 00 000 00 02"]
        },
        {
            "id": "company_ids",
            "title": {"uk": "Коди ЄДРПОУ", "en": "Company codes"},
            "prompt": {
                "uk": "Тепер коди ЄДРПОУ: спершу замовника, потім виконавця. Якщо виконавець ФОП, напишіть його ІПН.",
                "en": "Now the company codes (ЄДРПОУ): first the customer’s, then the contractor’s. A sole trader has a tax number of 10 digits instead.",
            },
            "fields": ["customer_edrpou", "performer_edrpou"],
            "example": ["00000001", "00000002"]
        },
        {
            "id": "banking",
            "title": {"uk": "Рахунки IBAN", "en": "IBANs"},
            "prompt": {
                "uk": "Далі рахунки: IBAN замовника, за ним IBAN виконавця.",
                "en": "Next, the bank accounts: the customer’s IBAN, then the contractor’s.",
            },
            "fields": ["customer_iban", "performer_iban"],
            "example": ["UA00 0000 0000 0000 0000 0000 0000 1", "UA00 0000 0000 0000 0000 0000 0000 2"]
        },
        {
            "id": "addresses",
            "title": {"uk": "Поштові адреси", "en": "Postal addresses"},
            "prompt": {
                "uk": "Майже все. Яка поштова адреса в замовника і яка у виконавця? Індекс теж потрібен.",
                "en": "Almost done. What are the postal addresses of the customer and the contractor? Include the postal code.",
            },
            "fields": ["customer_postal_address_and_zip_code", "performer_postal_address_and_zip_code"],
            "example": ["00001, м. Львів, вул. Вигадана, 1", "00002, м. Львів, вул. Вигадана, 2"]
        },
        {
            "id": "terms",
            "title": {"uk": "Строки й оплата", "en": "Payment and period"},
            "prompt": {
                "uk": "І останнє, умови. До якого числа місяця підписувати акт? Скільки днів дати на оплату? І на який строк укладаєте договір?",
                "en": "Last, the terms. By which day of the month is the act signed? How many days are there to pay? And how long does the contract last?",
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
