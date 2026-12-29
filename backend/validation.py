from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError, field_validator
from typing_extensions import Annotated
from typing import Dict, Type
import datetime
import re

MONTHS = ("січ", "лют", "бер", "кві", "тра", "чер", "лип", "сер", "вер", "жов", "лис", "гру")
MONTHS_UK = ("січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня")
MONTHS_EN = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
UKRAINIAN = "А-ЩЬЮЯҐЄІЇа-щьюяґєії"
GENITIVE = {"рік": "року", "роки": "років", "місяць": "місяця", "місяці": "місяців", "один": "одного", "два": "двох", "три": "трьох"}

def ukrainian_date(text: str) -> str:
    """Дати, яких договір українською не знає: 2027-01-20 -> 20.01.2027, January 20, 2027 -> 20 січня 2027 року"""
    text = re.sub(r"(?<![\d-])((?:19|20)\d\d)-(\d\d)-(\d\d)(?![\d-])", r"\3.\2.\1", text)
    month = rf"(?P<month>{'|'.join(f'{m[:3]}(?:{m[3:]})?' if m[3:] else m for m in MONTHS_EN)})\.?"
    day, year = r"(?P<day>\d{1,2})(?:st|nd|rd|th)?", r",?\s+(?P<year>\d{4})\b"

    def words(m):
        number = next(i for i, name in enumerate(MONTHS_EN) if name.startswith(m["month"].lower()))
        return f"{m['day']} {MONTHS_UK[number]} {m['year']} року"
    for pattern in (rf"\b{month}\s+{day}{year}", rf"\b{day}\s+(?:of\s+)?{month}{year}"):
        text = re.sub(pattern, words, text, flags=re.I)
    return text

def genitive(period: str) -> str:
    """У шаблоні вже надруковано «протягом», тому «1 рік» стає «1 року»"""
    return re.sub(r"[а-яіїєґ]+", lambda m: GENITIVE.get(m[0].lower(), m[0]), period)

# --- 1. М'ЯКІ ВАЛІДАТОРИ (Виправляють, а не сварять) ---
# ValueError(українською, англійською): інтерфейс показує мову, яку обрав користувач

def validate_pib_soft(v: str) -> str:
    """
    М'яка перевірка ПІБ:
    - Автоматично робить перші літери великими.
    - Видаляє зайві пробіли.
    - Вимагає хоча б 2 слова.
    """
    v = v.strip(' «»„“”"')
    v = re.sub(r'\s+', ' ', v)
    parts = v.split(' ')

    if len(parts) < 2:
        raise ValueError("Введіть Прізвище та Ім'я (мінімум 2 слова).", "Enter the surname and the name (at least 2 words).")
    if not re.fullmatch(rf"[{UKRAINIAN}'’ʼ. -]+", v) or len(parts) > 5:
        raise ValueError("Напишіть лише ім'я, українськими літерами й без цифр, наприклад Петренко Петро Петрович.",
                         "Write only the name, in Ukrainian letters and without digits, for example Петренко Петро Петрович.")

    # Авто-виправлення: кожне слово з великої літери. str.title() тут не підходить: "дем'яненко" стане "Дем'Яненко"
    return re.sub(r'(^|[\s-])(\w)', lambda m: m[1] + m[2].upper(), v.lower())

def validate_city_soft(v: str) -> str:
    """
    М'яка перевірка міста:
    - Автоматично робить першу літеру великою.
    """
    v = v.strip(' «»„“”"')
    if not v:
        raise ValueError("Вкажіть назву міста.", "Enter the name of the city.")
    if not re.fullmatch(rf"[{UKRAINIAN}][{UKRAINIAN}'’ʼ. -]+", v):
        raise ValueError("Напишіть місто українськими літерами, наприклад Львів.", "Write the city in Ukrainian letters, for example Львів.")

    # Авто-виправлення: Перша літера велика, решта як є (щоб не псувати 'смт. Київ')
    if len(v) > 0:
        v = v[0].upper() + v[1:]

    return v

def validate_enterprise(v: str) -> str:
    # Лапки вже є в шаблоні: Приватне підприємство „{{enterprise}}”
    v = v.strip(' «»„“”"\'')
    if len(v) < 2 or not re.search(r"[^\W\d_]", v):
        raise ValueError("Вкажіть назву підприємства.", "Enter the name of the company.")
    return v

def validate_address_simple(v: str) -> str:
    v = v.strip()
    if not re.search(r"(?<!\d)\d{5}(?!\d)", v) or not re.search(rf"[{UKRAINIAN}]{{3}}", v):
        raise ValueError("Адреса має містити індекс із 5 цифр і бути українською, наприклад 00003, м. Одеса, вул. Нова, 3.",
                         "The address needs a 5-digit postal code and has to be in Ukrainian, for example 00003, м. Одеса, вул. Нова, 3.")
    return v

def validate_date(v: str) -> str:
    """Дата цифрами або словами, яка є в календарі. Зберігається так, як її написав користувач."""
    v = ukrainian_date(v)
    m = re.fullmatch(r'[«„“"]?(\d{1,2})[»”“"]?(?:[./-](\d{1,2})[./-]|\s+([а-яіїєґ]+)\s+)(\d{4})(?:\s*р(?:оку|\.)?)?', v, re.I)
    if not m:
        raise ValueError("Вкажіть дату, наприклад 15.01.2027 або 15 січня 2027 року.", "Enter a date, for example 15.01.2027 or 15 січня 2027 року.")
    day, month, word, year = m.groups()
    try:
        datetime.date(int(year), int(month or MONTHS.index(word[:3].lower()) + 1), int(day))
    except ValueError:  # немає такого дня або такого місяця
        raise ValueError("Такої дати немає в календарі.", "There is no such date in the calendar.")
    return v

def validate_period(v: str) -> str:
    """Строк, а не дата закінчення: «1 року», «6 місяців», «90 днів»."""
    if not re.search(r"(?:\d|\bод[ин]\w*|\bдв\w+|\bтр\w+|\bпів)\D*(?:рок|рік|місяц|тиж|дн|ден)", v, re.I) or re.search(r"\bдо\b|\d{4}", v, re.I):
        raise ValueError("Вкажіть строк, а не дату: 1 року або 6 місяців.", "Enter a length, not a date: 1 року (1 year) or 6 місяців (6 months).")
    return genitive(v)

def validate_edrpou_tin_checksum(v: str | int) -> str:
    """ЄДРПОУ (8) або ІПН (10). Тут залишаємо суворість, бо це офіційний код."""
    v = str(v).strip()
    if not v.isdigit():
        raise ValueError('Код має містити тільки цифри.', "The code may contain digits only.")

    length = len(v)
    if length not in (8, 10):
        raise ValueError(f'Код має містити 8 (ЄДРПОУ) або 10 (ІПН) цифр. Ви ввели: {length}.', f'The code must have 8 digits (company) or 10 (person). You entered {length}.')
    return v

def validate_iban_simple(v: str) -> str:
    """
    М'яка перевірка IBAN.
    Перевіряємо тільки довжину та 'UA'. Математичну перевірку прибираємо,
    бо користувачі часто помиляються в одній цифрі, а це блокує роботу.
    """
    v = v.replace(" ", "").upper()
    if not v.startswith("UA"):
         raise ValueError('IBAN має починатися з UA.', "The IBAN must start with UA.")

    if len(v) != 29:
        raise ValueError(f'IBAN має містити 29 символів. Ви ввели: {len(v)}.', f'The IBAN must have 29 characters. You entered {len(v)}.')

    return v

def validate_ua_phone(v: str | int) -> str:
    """Авто-форматування телефону"""
    v = str(v).strip()
    # Залишаємо тільки цифри
    digits = re.sub(r'[^\d]', '', v)

    # Логіка авто-доповнення
    if len(digits) == 10 and digits.startswith('0'): # 0991234567
        return '+38' + digits
    elif len(digits) == 12 and digits.startswith('380'): # 380991234567
        return '+' + digits
    elif len(digits) == 9: # 991234567 (без нуля - рідко, але буває)
        return '+380' + digits

    # Якщо після всіх маніпуляцій формат не +380...
    full_format = '+' + digits if not digits.startswith('+') else digits

    if len(digits) > 15:
        raise ValueError(f'Номер телефону занадто довгий. Ви ввели цифр: {len(digits)}.', f'The phone number is too long. You entered {len(digits)} digits.')
    if not re.match(r'^\+380\d{9}$', full_format):
         # Не кидаємо помилку, якщо це схоже на правду, просто повертаємо як є,
         # або кидаємо м'яку помилку
         if len(digits) < 10:
             raise ValueError('Номер телефону занадто короткий.', "The phone number is too short.")
         if digits.startswith(('0', '80', '380')):  # український номер, у якому бракує цифри або є зайва
             raise ValueError(f'Номер телефону має містити 10 цифр, наприклад 0991234567. Ви ввели: {len(digits)}.', f'A phone number has 10 digits, for example 0991234567. You entered {len(digits)}.')

    return full_format

# --- 2. ТИПИ ДАНИХ (ANNOTATED) ---

SoftPIB = Annotated[str, AfterValidator(validate_pib_soft)]
SoftCity = Annotated[str, AfterValidator(validate_city_soft)]
EnterpriseName = Annotated[str, AfterValidator(validate_enterprise)]
ContractDate = Annotated[str, AfterValidator(validate_date)]
ContractPeriod = Annotated[str, AfterValidator(validate_period)]
SimpleAddress = Annotated[str, AfterValidator(validate_address_simple)]
UaPhoneType = Annotated[str, AfterValidator(validate_ua_phone)]
ValidOrganizationCode = Annotated[str, AfterValidator(validate_edrpou_tin_checksum)]
SimpleIban = Annotated[str, AfterValidator(validate_iban_simple)]

# --- 3. СХЕМА ДОГОВОРУ ---

class NadannyaPoslugSchema(BaseModel):
    # Поля перевіряються по одному, у міру того як їх вводять
    model_config = ConfigDict(validate_assignment=True)

    # Основні поля
    city: SoftCity = Field(description="Місто укладання")
    enterprise: EnterpriseName = Field(description="Назва підприємства")
    date: ContractDate = Field(description="Дата укладення")

    # Учасники
    full_name_customer: SoftPIB = Field(description="ПІБ Замовника")
    full_name_performer: SoftPIB = Field(description="ПІБ Виконавця")

    # Контакти
    customer_phone_number: UaPhoneType
    performer_phone_number: UaPhoneType

    # Реквізити
    customer_edrpou: ValidOrganizationCode
    performer_edrpou: ValidOrganizationCode
    customer_iban: SimpleIban
    performer_iban: SimpleIban

    # Адреси
    customer_postal_address_and_zip_code: SimpleAddress = Field(description="Адреса Замовника")
    performer_postal_address_and_zip_code: SimpleAddress = Field(description="Адреса Виконавця")

    # Умови договору
    date_act_signed: int = Field(description="День підписання акту")
    money_transfer_deadline: int = Field(description="Днів на оплату")
    contract_validity_period: ContractPeriod = Field(description="Строк дії договору")

    @field_validator('date_act_signed', 'money_transfer_deadline', mode='before')
    @classmethod
    def parse_int_flexible(cls, v):
        """"до 5 числа" -> 5, "10 днів" -> 10"""
        digits = re.search(r'\d+', str(v))
        if not digits or int(digits[0]) == 0:
            raise ValueError('Вкажіть число.', "Enter a number.")
        return int(digits[0])

    @field_validator('date_act_signed')
    @classmethod
    def check_day_of_month(cls, v):
        if v > 31:
            raise ValueError('Число місяця має бути від 1 до 31.', "The day of the month must be from 1 to 31.")
        return v

    @field_validator('money_transfer_deadline')
    @classmethod
    def check_days_to_pay(cls, v):
        if v > 365:
            raise ValueError('Днів на оплату має бути не більше ніж 365.', "The number of days to pay must be 365 or less.")
        return v

# --- 4. РЕЄСТР ШАБЛОНІВ ---

TEMPLATE_REGISTRY: Dict[str, Type[BaseModel]] = {
    "nadannya_poslug": NadannyaPoslugSchema,
}

# --- 5. ГОЛОВНА ФУНКЦІЯ ВАЛІДАЦІЇ ---

def clean_text(v) -> str:
    """Прибирає зайві пробіли та керівні символи, які не можна записати в DOCX."""
    return " ".join("".join(c for c in str(v) if c.isprintable() or c.isspace()).split())

def normalize_answers(template_code: str, answers: dict) -> tuple[dict, list[dict]]:
    """
    Перевіряє кожне поле окремо. Повертає виправлені значення, готові до запису
    в договір, і список помилок. Порожні значення пропускає.
    """
    schema_class = TEMPLATE_REGISTRY.get(template_code)
    draft = schema_class.model_construct() if schema_class else None
    clean, errors = {}, []

    for field, value in answers.items():
        value = "" if value is None else clean_text(value)
        if not value:
            continue
        if schema_class and field in schema_class.model_fields:
            try:
                setattr(draft, field, value)
                value = getattr(draft, field)
            except ValidationError as e:
                uk, en = e.errors()[0]["ctx"]["error"].args
                errors.append({"field": field, "value": value, "message": {"uk": uk, "en": en}})
                continue
        clean[field] = value

    return clean, errors
