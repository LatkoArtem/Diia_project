"""
Метадані про поля для AI-driven розмов.
Замість жорстких промптів, AI отримує контекст і сам веде діалог.
"""

from typing import List

# Метадані для кожного поля
FIELD_METADATA = {
    "city": {
        "description": "Місто, де укладається договір",
        "purpose": "Вказується в шапці договору для фіксації місця укладення",
        "example": "Київ, Львів, Одеса"
    },
    "enterprise": {
        "description": "Назва приватного підприємства замовника, без форми власності й лапок",
        "purpose": "У шаблоні вже надруковано: Приватне підприємство „...”",
        "example": "Вигадана Ромашка"
    },
    "date": {
        "description": "Дата укладення договору",
        "purpose": "Офіційна дата підписання договору",
        "example": "15 січня 2025 року, 15.01.2025"
    },
    "full_name_customer": {
        "description": "ПІБ директора замовника (в родовому відмінку)",
        "purpose": "Хто отримує послуги",
        "example": "Іваненка Івана Івановича"
    },
    "full_name_performer": {
        "description": "ПІБ виконавця (в називному відмінку)",
        "purpose": "Хто надає послуги",
        "example": "Петренко Петро Петрович"
    },
    "customer_phone_number": {
        "description": "Номер телефону замовника",
        "purpose": "Для контактів",
        "example": "+380991234567"
    },
    "performer_phone_number": {
        "description": "Номер телефону виконавця",
        "purpose": "Для контактів",
        "example": "+380997654321"
    },
    "customer_edrpou": {
        "description": "Код ЄДРПОУ замовника (8 цифр)",
        "purpose": "Унікальний ідентифікатор організації в державному реєстрі",
        "example": "12345678"
    },
    "performer_edrpou": {
        "description": "Код ЄДРПОУ виконавця (8 цифр)",
        "purpose": "Унікальний ідентифікатор організації в державному реєстрі",
        "example": "87654321"
    },
    "customer_iban": {
        "description": "IBAN замовника",
        "purpose": "Банківський рахунок для переказу коштів",
        "example": "UA123456789012345678901234567"
    },
    "performer_iban": {
        "description": "IBAN виконавця",
        "purpose": "Банківський рахунок для отримання оплати",
        "example": "UA987654321098765432109876543"
    },
    "customer_postal_address_and_zip_code": {
        "description": "Поштова адреса замовника з індексом",
        "purpose": "Юридична адреса для листування та документів",
        "example": "01001, м. Київ, вул. Хрещатик, 1"
    },
    "performer_postal_address_and_zip_code": {
        "description": "Поштова адреса виконавця з індексом",
        "purpose": "Юридична адреса для листування та документів",
        "example": "02000, м. Київ, вул. Шевченка, 10"
    },
    "date_act_signed": {
        "description": "Число місяця для підписання акту (1-31)",
        "purpose": "Щомісячний дедлайн для підписання акту виконаних робіт",
        "example": "15 (тобто до 15-го числа кожного місяця)"
    },
    "money_transfer_deadline": {
        "description": "Кількість днів на оплату",
        "purpose": "Термін, протягом якого замовник повинен оплатити послуги після підписання акту",
        "example": "5 (днів)"
    },
    "contract_validity_period": {
        "description": "Строк дії договору (в родовому відмінку)",
        "purpose": "У шаблоні вже надруковано: договір діє протягом ...",
        "example": "1 року, 6 місяців"
    }
}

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
