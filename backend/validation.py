from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError, field_validator
from typing_extensions import Annotated
from typing import Dict, Type
import datetime
import re

MONTHS = ("січ", "лют", "бер", "кві", "тра", "чер", "лип", "сер", "вер", "жов", "лис", "гру")
MONTHS_UK = ("січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня")
MONTHS_EN = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
UKRAINIAN = "А-ЩЬЮЯҐЄІЇа-щьюяґєії"
GENITIVE = {"рік": "року", "роки": "років", "місяць": "місяця", "місяці": "місяців", "день": "дня", "дні": "днів", "тиждень": "тижня", "тижні": "тижнів",
            "один": "одного", "два": "двох", "три": "трьох"}

# Форми власності, для яких цей шаблон не підходить: у ньому надруковано «Приватне підприємство»
OTHER_FORM = (r"ООО|ОАО|ЗАО|ИП|ТОВ|Т\.\s?О\.\s?В\.?|ТзОВ|ТДВ|АТ|ПАТ|ПрАТ|ВАТ|ЗАТ|ФОП|СПД|ДП|КП|КНП|ГО|ОСББ|ФГ|СФГ|LLC|Ltd|Inc|JSC"
              r"|(?:[\w'’ʼ-]+(?:е|ого)\s+){0,2}товариств\w*(?:\s+з\s+\w+\s+\w+)?|(?:державн|комунальн|спільн|дочірн|казенн)\w+(?:\s+[\w'’ʼ-]+(?:е|ого))*\s+підприємств\w*"
              r"|фізичн\w+\s+особ\w*(?:\s*[-–—]\s*підприєм\w+)?|фермерськ\w+\s+господарств\w*|кооператив\w*|громадськ\w+\s+організаці\w*|благодійн\w+\s+(?:фонд|організаці)\w*")
# «АТ-Сервіс» і «Агро-АТ» це назви: літери форми там частина слова
FORM = rf"(?<!\w)(?<!\w-)(?:{OTHER_FORM})(?!\w|-\w)"
# Назва в лапках, зокрема з лапками всередині: «Торговий дім "Ромашка"»
QUOTED = r"(?:«(?:[^«»]|«[^«»]*»)+»|[„“\"][^”“\"]+[”“\"])"
SMALLTALK = (r"\W*(?:так|ні|ок|ok|добре|гаразд|далі|стоп|дякую|спасибі|привіт|вітаю|здрастуйте|до\s+побачення"
             r"|добр(?:ий|ого|ої)\s+(?:день|ранок|вечір|дня|ранку|вечора|ночі))\W*")

# Міста на -а та -я, які впізнаємо й у знахідному відмінку («Одесу»), і в інших («Одеси», «Одесі»). Назви на -ка, -иця, -ія та -ава видно без списку
CITIES_A = ("алушт|балт|борзн|буд|буч|волновах|ворожб|герц|городн|деражн|долин|дружб|золотонош|ічн|кодим|коломи|мен|мереф|надвірн|одес|помічн|попасн|праг|риг|роздільн"
            "|середин|сквир|славут|сміл|таращ|теребовл|вишн|шпол|ялт")
ACCUSATIVE = (rf"(?<![\w'’ʼ])(?!(?:турк|йорк|городк)у(?!\w))(?:{CITIES_A}|[\w'’ʼ]*(?:[^\W_аеєиіїоуюя]к|иц|(?<!сл)[ая]в|братислав|[кр]в|і))[ую](?![\w'’ʼ])"
              r"|[\w'’ʼ]*[вклнрсхш][ую](?=\s\w)")  # прикметник: «Білу Церкву»
# Закінчення, яких назва міста в називному відмінку майже не має. Винятки нижче, решту людина бере в лапки
EXTRA_WORD = r"^(?:[ву]|на|до|зі?|із|смт|с|село|селище)(?![\w'’ʼ-])|^(?-i:[а-яіїєґ]).*\s(?-i:[А-ЯІЇЄҐ])"  # «в Одесі», «краще Одеса»
OTHER_CASE = (r"^\S+[сцз]ьк[ау]$|(?:[оеє]в[аіу]|ому|ого|(?:ій|ої|ого|их)\s.*|(?:город|град|дніпр|житомир|херсон|йорк)а|поля|[ая]х|[бвдзлмпрстфжшн]і|[иі]ї|(?:и|[аяо][вн]|їн|[рптд])ці|(?:[ая]в|[ії]вк)и"
              rf"|(?<![\w'’ʼ])(?:{CITIES_A})[иі]|[^\W_аеоу]у|ю)$")
NOT_A_CASE = (r"(?<![\w'’ʼ])(?:нью|баку|порту|катманду|тарту|пярну|корфу|паулу|тбілісі|делі|маямі|майамі|найробі|дабі|джібуті|барі|алегрі|рені|плавні|ківерці|кошиці|лозова|женева|нова"
              r"|долинська|руська|бузька|дніпровська|мостиська|монастириська|родинська)(?!\w)")

# Основи жіночих імен: «Анна» називний відмінок, «Анни» родовий. Олександра, Богдана чи Євгенія сюди не входять: так само звучить родовий відмінок чоловічого імені
WOMEN = ("алін|алл|альбін|анастасі|анжел|анжелік|анн|антонін|василин|веронік|вікторі|вір|галин|ганн|дарин|дарі|діан|емілі|єв|єлизавет|жанн|зінаїд|злат|зо|зорян|іванн|інн|ірин"
         "|каролін|катерин|ксені|ларис|ліді|лілі|людмил|маргарит|марин|марі|мелані|наді|натал|наталі|нел|нін|оксан|олен|ольг|полін|раїс|світлан|сніжан|соломі|софі|таїсі|тамар|тетян"
         "|улян|христин|юлі|ярин")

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

def without_full_stop(v: str) -> str:
    """Кінець речення не частина значення: «Одеса.» -> «Одеса». Крапка після ініціалу лишається: «Петренко П.П.»"""
    return re.sub(r"(?<![\s.]\w)(?<=[\w»”“\"])[.!]+$", "", v.strip())

def validate_pib_soft(v: str, example: str = "Петренко Петро Петрович") -> str:
    """
    М'яка перевірка ПІБ:
    - Автоматично робить перші літери великими.
    - Видаляє зайві пробіли.
    - Вимагає хоча б 2 слова.
    """
    v = without_full_stop(v).strip(' «»„“”"')
    v = re.sub(r'\s+', ' ', v)
    v = re.sub(r"^(?:в особі )?директор\w* ", "", v, flags=re.I)  # «в особі директора» вже надруковано в шаблоні
    parts = v.split(' ')

    if len(parts) < 2:
        raise ValueError("Введіть Прізвище та Ім'я (мінімум 2 слова).", "Enter the surname and the name (at least 2 words).")
    if not re.fullmatch(rf"[{UKRAINIAN}'’ʼ. -]+", v) or len(parts) > 5 or re.fullmatch(SMALLTALK, v, re.I) or re.search(r"\s(?:чи|або|та|і|й)\s", v, re.I):
        raise ValueError(f"Напишіть лише ім'я, українськими літерами й без цифр, наприклад {example}.",
                         f"Write only the name, in Ukrainian letters and without digits, for example {example}.")

    # Авто-виправлення: кожне слово з великої літери. str.title() тут не підходить: "дем'яненко" стане "Дем'Яненко"
    return re.sub(r'(^|[\s.-])(\w)', lambda m: m[1] + m[2].upper(), v.lower())

def validate_genitive(v: str) -> str:
    """
    У договорі перед цим іменем надруковано «в особі директора». Закінчення видають називний відмінок:
    «Іваненко», «Петрович» без зміни лишаються тільки в жінки, а тоді її ім'я закінчується на -и чи -і.
    """
    words = [w for w in v.split() if not w.endswith(".")]
    same = [w for w in words if re.search(r"(?:[бвгґджзйклмнпрстфцчшщь]|(?<![иі])х|[клр]о)$", w)]  # прізвище «Черних» не відмінюється
    if same and len(words) == 1:
        raise ValueError("З ініціалами не видно відмінка. Напишіть ім'я повністю, наприклад Іваненка Івана Івановича.",
                         "Initials hide the grammatical case. Write the full name in the genitive, for example Іваненка Івана Івановича.")
    nominative = rf"(?<![\w'’ʼ])(?:(?:{WOMEN})[ая]|микола|микита|ілля|лука|кузьма|сава|хома)(?![\w'’ʼ])|(?:[ії]вна|[сцз]ька)(?!\w)"
    if re.search(nominative, v, re.I) or len(same) > 1 or same and any(w[-1] not in "иії" for w in words if w not in same):
        raise ValueError("Потрібен родовий відмінок, як у фразі «в особі директора Іваненка Івана Івановича».",
                         "The name needs the genitive case, as in «в особі директора Іваненка Івана Івановича».")
    return v

def validate_nominative(v: str) -> str:
    if re.search(rf"(?:[оеє]вича|лліча|енка|[ії]вни|ого|ої)\b|(?<![\w'’ʼ])(?:{WOMEN})[иї]\b", v, re.I):
        raise ValueError("Потрібен називний відмінок, наприклад Петренко Петро Петрович.",
                         "The name needs the nominative case, for example Петренко Петро Петрович.")
    return v

def validate_city_soft(v: str) -> str:
    """
    М'яка перевірка міста:
    - Автоматично робить першу літеру великою.
    - Повертає знахідний відмінок до називного, коли назву видно напевно: «зміни місто на Білу Церкву» -> «Біла Церква».
    - Інші відмінки й невідомі назви на -у просить написати ще раз. Назву в лапках лишає такою, як є: «Тарту» не відмінюється.
    """
    v = re.sub(r"^(?:м[.\s]|місто\s)\s*", "", without_full_stop(v), flags=re.I)  # «м.» уже надруковано в шаблоні
    exact, v = re.fullmatch(QUOTED, v), v.strip(' «»„“”"')
    if not v or not exact and re.search(rf"^{SMALLTALK}$|(?<![\w-])(?-i:ПП)(?![\w-])|(?-i:{FORM})", v, re.I):
        raise ValueError("Вкажіть назву міста.", "Enter the name of the city.")
    if not re.fullmatch(rf"[{UKRAINIAN}][{UKRAINIAN}'’ʼ. -]+", v):
        raise ValueError("Напишіть місто українськими літерами, наприклад Львів.", "Write the city in Ukrainian letters, for example Львів.")
    if re.search(r"\s(?:чи|або|та|і|й)\s|\w\w\.\s", v, re.I):
        raise ValueError("Вкажіть лише одне місто.", "Enter one city only.")

    if not exact and not re.search(r"[\s-]на[\s-]", v, re.I):  # «Франкфурт-на-Одері», «Ростов-на-Дону»
        name = v if re.search(r"[сцз]ьку$", v, re.I) and not re.search(r"у-", v, re.I) else re.sub(ACCUSATIVE, lambda m: m[0][:-1] + "аяАЯ"["уюУЮ".index(m[0][-1])], v, flags=re.I)
        if re.search(EXTRA_WORD, name, re.I) or re.search(OTHER_CASE, re.sub(NOT_A_CASE, "", name, flags=re.I), re.I):
            raise ValueError("Напишіть лише назву міста в називному відмінку: Одеса, а не «в Одесі». Якщо назва саме така, візьміть її в лапки.",
                             "Write only the name of the city, in the nominative case: Одеса, not «в Одесі». If the name is exactly like this, put it in quotation marks.")
        v = name
    return v[0].upper() + v[1:]

def validate_enterprise(v: str) -> str:
    # Лапки вже є в шаблоні: Приватне підприємство «{{enterprise}}»
    v = re.sub(r"^(?:[ПЧ]П(?!\w|-\w)|приватне\s+підприємство)\s*", "", without_full_stop(v), flags=re.I)
    unquoted = re.sub(QUOTED, "", v)  # «Калина» ТОВ (Львів)
    if re.search(rf"^\W*{FORM}|{FORM}\W*$", v, re.I) or unquoted != v and re.search(FORM, unquoted):
        raise ValueError("Цей шаблон лише для приватного підприємства (ПП). Для ТОВ, АТ чи ФОП потрібен інший договір.",
                         "This template is only for a private enterprise (ПП). A ТОВ, АТ or ФОП needs another contract.")
    # Зовнішні лапки знімаємо лише парою: у назві «Торговий дім "Ромашка"» остання лапка своя
    while m := re.fullmatch(r"«([^«»]*(?:«[^«»]*»[^«»]*)*)»|[„“”\"']([^„“”\"]*)[”“\"']", v):
        v = (m[1] or m[2] or "").strip()
    if len(re.findall(r"[«»„“”\"]", v)) == 1:
        v = v.strip(' «»„“”"')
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

    if not re.fullmatch(r"UA\d*", v):
        raise ValueError('Після UA мають бути лише цифри.', "Only digits may follow UA.")
    if len(v) != 29:
        raise ValueError(f'Потрібно UA і 27 цифр, а у вас їх {len(v) - 2}.', f'The IBAN needs UA and 27 digits, and you entered {len(v) - 2}.')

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
    elif re.fullmatch(r"[3-9]\d{8}", digits): # 991234567 (без нуля - рідко, але буває). Якщо нуль є, бракує іншої цифри
        return '+380' + digits

    # Якщо після всіх маніпуляцій формат не +380...
    full_format = '+' + digits if not digits.startswith('+') else digits

    if len(digits) > 15:
        raise ValueError(f'Номер телефону занадто довгий. Ви ввели цифр: {len(digits)}.', f'The phone number is too long. You entered {len(digits)} digits.')
    if not re.match(r'^\+380\d{9}$', full_format):
         # Не кидаємо помилку, якщо це схоже на правду, просто повертаємо як є,
         # або кидаємо м'яку помилку
         if digits.startswith('380'):
             raise ValueError(f'Після +380 має бути 9 цифр, а у вас їх {len(digits) - 3}.', f'9 digits must follow +380, and you entered {len(digits) - 3}.')
         if digits.startswith(('0', '80')):  # український номер, у якому бракує цифри або є зайва
             raise ValueError(f'Номер телефону має містити 10 цифр, наприклад 0991234567. Ви ввели: {len(digits)}.', f'A phone number has 10 digits, for example 0991234567. You entered {len(digits)}.')
         if len(digits) < 10:
             raise ValueError('Номер телефону занадто короткий.', "The phone number is too short.")

    return full_format

def one_number(v) -> int:
    """"до 5 числа" -> 5, "10 днів" -> 10. З «5-7» вибирати за людину не можна."""
    numbers = re.findall(r'\d+', str(v))
    if len(numbers) != 1 or int(numbers[0]) == 0:
        raise ValueError('Вкажіть одне число.', "Enter one number.")
    return int(numbers[0])

def validate_days(v: str) -> str:
    """Після слова «протягом»: «5» -> «5 днів», «1» -> «1 дня», «21 робочий день» -> «21 робочого дня»."""
    days = one_number(v)
    if days > 365:
        raise ValueError('Днів на оплату має бути не більше ніж 365.', "The number of days to pay must be 365 or less.")
    if re.search(r"тиж|міся|рок|рік|годин", v, re.I):
        raise ValueError('Вкажіть строк у днях, наприклад 5.', "Enter the number of days, for example 5.")
    one = days % 10 == 1 and days % 100 != 11
    kind = re.search(r"банківськ|робоч|календарн", v, re.I)
    return f"{days} {kind[0].lower() + ('ого' if one else 'их') + ' ' if kind else ''}{'дня' if one else 'днів'}"

# --- 2. ТИПИ ДАНИХ (ANNOTATED) ---

DirectorName = Annotated[str, AfterValidator(lambda v: validate_pib_soft(v, "Іваненка Івана Івановича")), AfterValidator(validate_genitive)]
PerformerName = Annotated[str, AfterValidator(validate_pib_soft), AfterValidator(validate_nominative)]
SoftCity = Annotated[str, AfterValidator(validate_city_soft)]
EnterpriseName = Annotated[str, AfterValidator(validate_enterprise)]
ContractDate = Annotated[str, AfterValidator(validate_date)]
DaysToPay = Annotated[str, AfterValidator(validate_days)]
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
    full_name_customer: DirectorName = Field(description="ПІБ Замовника")
    full_name_performer: PerformerName = Field(description="ПІБ Виконавця")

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
    date_act_signed: int = Field(description="День підписання акта")
    money_transfer_deadline: DaysToPay = Field(description="Днів на оплату")
    contract_validity_period: ContractPeriod = Field(description="Строк дії договору")

    @field_validator('date_act_signed', mode='before')
    @classmethod
    def parse_int_flexible(cls, v):
        return one_number(v)

    @field_validator('date_act_signed')
    @classmethod
    def check_day_of_month(cls, v):
        if v > 31:
            raise ValueError('Число місяця має бути від 1 до 31.', "The day of the month must be from 1 to 31.")
        return v

    @field_validator('customer_edrpou')
    @classmethod
    def check_company_code(cls, v):
        if len(v) != 8:  # 10 цифр має код людини, а замовник тут завжди підприємство
            raise ValueError('Код підприємства має 8 цифр.', "The code of a company has 8 digits.")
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
