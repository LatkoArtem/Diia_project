"""
Метадані про поля для AI-driven розмов.
Замість жорстких промптів, AI отримує контекст і сам веде діалог.
"""

from typing import List

# Метадані для кожного поля. title і hint бачить користувач, решту читає мовна модель
FIELD_METADATA = {
    "city": {
        "title": {"uk": "Місто", "en": "City"},
        "hint": {"uk": "У називному відмінку", "en": "In Ukrainian: Львів"},
        "description": "Місто, де укладається договір",
        "purpose": "Вказується в шапці договору для фіксації місця укладення",
        "example": "Київ, Львів, Одеса"
    },
    "enterprise": {
        "title": {"uk": "Назва підприємства", "en": "Company name"},
        "hint": {"uk": "Лише приватне підприємство, назва без лапок", "en": "A private enterprise, the name without quotation marks"},
        "description": "Назва приватного підприємства замовника, без форми власності й лапок",
        "purpose": "У шаблоні вже надруковано: Приватне підприємство «...»",
        "example": "Вигадана Ромашка"
    },
    "date": {
        "title": {"uk": "Дата договору", "en": "Contract date"},
        "hint": {"uk": "Цифрами або словами", "en": "Digits or words: 15.01.2027"},
        "description": "Дата укладення договору",
        "purpose": "Офіційна дата підписання договору",
        "example": "15 січня 2025 року, 15.01.2025"
    },
    "full_name_customer": {
        "title": {"uk": "ПІБ директора замовника", "en": "Customer's director"},
        "hint": {"uk": "Після слів «в особі директора»: Іваненка Івана Івановича", "en": "In the genitive case: Іваненка Івана Івановича"},
        "description": "ПІБ директора замовника (в родовому відмінку)",
        "purpose": "Хто отримує послуги",
        "example": "Іваненка Івана Івановича"
    },
    "full_name_performer": {
        "title": {"uk": "ПІБ виконавця", "en": "Contractor's name"},
        "hint": {"uk": "У називному відмінку: Петренко Петро Петрович", "en": "In the nominative case: Петренко Петро Петрович"},
        "description": "ПІБ виконавця (в називному відмінку)",
        "purpose": "Хто надає послуги",
        "example": "Петренко Петро Петрович"
    },
    "customer_phone_number": {
        "title": {"uk": "Телефон замовника", "en": "Customer's phone"},
        "hint": {"uk": "10 цифр, код країни додасться сам", "en": "10 digits, the country code is added"},
        "description": "Номер телефону замовника",
        "purpose": "Для контактів",
        "example": "+380991234567"
    },
    "performer_phone_number": {
        "title": {"uk": "Телефон виконавця", "en": "Contractor's phone"},
        "hint": {"uk": "10 цифр, код країни додасться сам", "en": "10 digits, the country code is added"},
        "description": "Номер телефону виконавця",
        "purpose": "Для контактів",
        "example": "+380997654321"
    },
    "customer_edrpou": {
        "title": {"uk": "ЄДРПОУ замовника", "en": "Customer's company code"},
        "hint": {"uk": "8 цифр", "en": "8 digits"},
        "description": "Код ЄДРПОУ замовника (8 цифр)",
        "purpose": "Унікальний ідентифікатор організації в державному реєстрі",
        "example": "12345678"
    },
    "performer_edrpou": {
        "title": {"uk": "ЄДРПОУ виконавця", "en": "Contractor's company code"},
        "hint": {"uk": "8 цифр, для ФОП 10", "en": "8 digits, or 10 for a sole trader"},
        "description": "Код ЄДРПОУ виконавця (8 цифр)",
        "purpose": "Унікальний ідентифікатор організації в державному реєстрі",
        "example": "87654321"
    },
    "customer_iban": {
        "title": {"uk": "IBAN замовника", "en": "Customer's IBAN"},
        "hint": {"uk": "UA і 27 цифр", "en": "UA and 27 digits"},
        "description": "IBAN замовника",
        "purpose": "Банківський рахунок для переказу коштів",
        "example": "UA123456789012345678901234567"
    },
    "performer_iban": {
        "title": {"uk": "IBAN виконавця", "en": "Contractor's IBAN"},
        "hint": {"uk": "UA і 27 цифр", "en": "UA and 27 digits"},
        "description": "IBAN виконавця",
        "purpose": "Банківський рахунок для отримання оплати",
        "example": "UA987654321098765432109876543"
    },
    "customer_postal_address_and_zip_code": {
        "title": {"uk": "Адреса замовника", "en": "Customer's address"},
        "hint": {"uk": "З поштовим індексом", "en": "With the postal code"},
        "description": "Поштова адреса замовника з індексом",
        "purpose": "Юридична адреса для листування та документів",
        "example": "01001, м. Київ, вул. Хрещатик, 1"
    },
    "performer_postal_address_and_zip_code": {
        "title": {"uk": "Адреса виконавця", "en": "Contractor's address"},
        "hint": {"uk": "З поштовим індексом", "en": "With the postal code"},
        "description": "Поштова адреса виконавця з індексом",
        "purpose": "Юридична адреса для листування та документів",
        "example": "02000, м. Київ, вул. Шевченка, 10"
    },
    "date_act_signed": {
        "title": {"uk": "День підписання акта", "en": "Day the act is signed"},
        "hint": {"uk": "Число місяця від 1 до 31", "en": "Day of the month, from 1 to 31"},
        "description": "Число місяця для підписання акта (1-31)",
        "purpose": "Щомісячний дедлайн для підписання акта виконаних робіт",
        "example": "15 (тобто до 15-го числа кожного місяця)"
    },
    "money_transfer_deadline": {
        "title": {"uk": "Строк оплати", "en": "Payment term"},
        "hint": {"uk": "Кількість днів, наприклад 5", "en": "The number of days, for example 5"},
        "description": "Кількість днів на оплату",
        "purpose": "Термін, протягом якого замовник повинен оплатити послуги після підписання акта",
        "example": "5 (днів)"
    },
    "contract_validity_period": {
        "title": {"uk": "Строк дії", "en": "Contract period"},
        "hint": {"uk": "У родовому відмінку: 1 року", "en": "In the genitive case: 1 року"},
        "description": "Строк дії договору (в родовому відмінку)",
        "purpose": "У шаблоні вже надруковано: договір діє протягом ...",
        "example": "1 року, 6 місяців"
    }
}

def get_title(field_name: str) -> dict:
    """Назва поля для користувача. Поле власного шаблону зветься так, як у файлі"""
    name = field_name.replace("_", " ")
    return FIELD_METADATA.get(field_name, {}).get("title") or {"uk": name, "en": name}

def get_field_description(field_name: str) -> str:
    """Повертає опис поля для AI"""
    meta = FIELD_METADATA.get(field_name, {})
    desc = meta.get("description", field_name)
    purpose = meta.get("purpose", "")
    example = meta.get("example", "")

    result = f"- {field_name}: {desc}"
    if purpose:
        result += f" (Призначення: {purpose})"
    if example:
        result += f" [Приклад: {example}]"

    return result

def get_fields_context(field_names: List[str]) -> str:
    """Створює контекст про поля для AI"""
    return "\n".join([get_field_description(f) for f in field_names])
