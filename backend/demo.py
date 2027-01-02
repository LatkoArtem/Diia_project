"""
Демо-режим без мовної моделі: значення з відповіді витягують прості правила.
Правила навмисно обережні: якщо незрозуміло, чиї це дані, краще перепитати, ніж
переплутати сторони договору. Вільну розмову демо не підтримує.
"""
import re

from field_groups import FIELD_GROUPS
from field_metadata import FIELD_METADATA, get_title
from validation import FORM, MONTHS, QUOTED, SMALLTALK, genitive, ukrainian_date

# Дату теж ловимо із зайвими цифрами, а не обрізаємо до схожої на правильну
DATE = rf"(?<!\d)\d+(?:[./-]\d+[./-]\d{{4,}}|\s+(?:{'|'.join(MONTHS)})[а-яіїєґ]*\s+\d{{4,}}(?:\s+року|\s*р\.)?)"
# Число перед «років» не може бути календарним роком («до кінця 2027 року») чи хвостом дробу
UNIT = r"(?:(?<!\d)(?<!\d[.,])\d{1,3}(?:[.,]\d)?|\b(?:один|одного|два|двох|три|трьох))\s*(?:рок\w*|рік|місяц\w*)"
PERIOD = rf"{UNIT}(?:\s+(?:(?:та|і|й)\s+)?{UNIT})?"
NUMBER = r"(?<!\d)\d+"
KIND = r"(?:\s+(?:банківськ|робоч|календарн|тиж|місяц)\w*)?"  # «5 банківських днів» не те саме, що 5 днів, а «2 тижні» пояснить validation.py
DAYS = r"\s*(?:[^\W\d]+\s+)?(?:дн|ден)\w*"
PARTY = r"\b(?:замовни|виконав)\w*"
INDEX = r"(?<!\d)\d{5}(?!\d)"

# Поля обох сторін. Для кодів, телефонів і IBAN навмисно ловимо й значення хибної
# довжини: тоді користувач побачить пояснення від validation.py, а правильне значення
# другої сторони не посяде місце першої.
PARTY_PATTERNS = {
    "phone_number": r"(?<![\d+])(?:\+?38)?[\s(-]*0(?:[\s()-]*\d){9}(?!\d)|(?<![\d+])\+?\d(?:[\s()-]*\d){4,}",
    "edrpou": r"(?<!\d)\d{3,}(?!\d)",
    "iban": r"\bUA(?:\s?\d)+|(?<!\w)(?:[^\W\d_]{2}\s?)?\d(?:\s?\d){9,}",
}

# Підписи, з яких видно, чиє це значення: «Місто: Київ», «ПП Калина», «оплата 5 днів»
LABELS = {
    "city": r"\bміст[оаі]\b|\bм(?=[.\s])",
    "enterprise": r"(?:\bназв\w*\s+)?(?:\bприватн\w+\s+)?\bпідприємств\w*|\bназв\w*(?-i:\s+(?:наш\w+\s+)?(?:компані|фірм)\w*)?|\b(?:називається|зветься)\b|\b(?:ПП|ТОВ)\b|\b(?:компані|фірм)\w*(?=\s*[:—–-])|(?<!\w\s)\b(?:компанія|фірма)(?=\s+(?-i:[А-ЯІЇЄҐ]))",
    "date": r"\bдат[аиу]\b",
    "date_act_signed": r"\bакт\w*|\bчисл\w*",
    "money_transfer_deadline": r"\b(?:оплат|переказ|перерахув)\w*|\bдн\w*(?=\s*[:—–-])",
    "contract_validity_period": r"\b(?:строк|термін|договор)\w*|\bдоговір\b",
}
BASIC = "|".join(LABELS[f] for f in ("city", "enterprise", "date"))
TERMS = "|".join(LABELS[f] for f in ("date_act_signed", "money_transfer_deadline", "contract_validity_period"))
AFTER_LABEL = rf"(?:[\s.:=—–-]|{PARTY})*+"  # *+ не віддає назад частину підпису, коли значення після нього немає
# Звичайна фраза замість назви, імені чи адреси. Список неповний: решту фраз видно лише в підсумку
PHRASE = (r"^я\s|\b(?:не|немає?|хочу|хочемо|можу|можна|треба|потріб\w+|давай|давайте|напишу|скажу|думаю|пізніше|потім|спочатку|зараз|поки"
          r"|[ув]чора|сьогодні|завтра|нічого|чому|навіщо|скільки|коли"
          r"|(?:неправильн|хибн|помилков|інш)\w*|насправді|саме|просто"
          r"|помили\w+|пропусти\w*|скасу\w+|невідом\w+|скласти|укласти|договір|договору"
          r"|(?:змін|замін|онов)(?:и|іть|ити|ю)|(?:виправ|постав)(?:те|ити|лю)?)\b")
# Значення після підпису тягнеться до розділового знака. Якщо в ньому є ще один підпис, межі не видно.
# «місто на Одеса», «місто з Києва на Одеса» — це вже виправлення, а не назва
VALUE = rf"(?!(?-i:на|з|із|зі)\s)(?P<words>(?:(?!{BASIC})[^,;\n])+)(?=[,;\n]|$)"

# Форма після назви: «Калина» ТОВ, Калина (ФОП). Беремо разом із назвою, щоб validation.py пояснив, чому цей шаблон не підходить
NAME_AND_FORM = (rf"(?:^|(?<=[,;!\n])|(?:{LABELS['enterprise']}){AFTER_LABEL}|(?=[«„“\"]))\s*(?<!\w)(?=[\w«„“\"])((?:{QUOTED}|(?!{BASIC})[^,;!\n«„“\"])+?[\s,:—–-]*"
                 rf"(?:\(\s*{FORM}\s*\)|{FORM}(?=\W*(?:[,;!\n]|$)|\s+(?:{BASIC}|(?-i:[увз]|на|до|із|зі|та|й|і)\s))))")
# Назва без підпису має починатися з великої літери на початку відповіді чи після коми
BEFORE_QUOTES = rf"(?P<before>(?=(?-i:(?:[ув]\s+)?[А-ЯІЇЄҐA-Z]))(?:(?!{BASIC}|{PARTY}|\b(?:компані|фірм)|{PHRASE})[^,;!\n:«„“\"])+?)[^\S\n]*{QUOTED}"
BUSINESS = r"(?:кафе|бар|ресторан|готель|магазин|крамниця|салон|ательє|студія|агенція|агентство|бюро|центр|клініка|аптека|школа|клуб|фабрика|завод|група)\b"  # «Кафе "Ранок"» це назва, а не місто Кафе

# За цими словами в режимі перевірки впізнаємо поле, яке треба змінити. Порядок важливий.
KEYWORDS = [
    (r"єдрпоу|іпн|\bкод[ауи]?\b", "edrpou"),
    (r"iban|рахун", "iban"),
    (r"телефон|номер", "phone_number"),
    (r"адрес|індекс", "postal_address_and_zip_code"),
    (r"\bпіб\b|прізвищ|\bім['’ʼ]|батьков", "full_name"),
    (r"\bміст", "city"),
    (r"підприємств|компан|\bназв", "enterprise"),
    (r"оплат|переказ|перерахув", "money_transfer_deadline"),
    (r"\bакт|\bчисл(?!\w*\s+дн)", "date_act_signed"),
    (r"строк|термін", "contract_validity_period"),
    (r"\bдн", "money_transfer_deadline"),
    (r"\bдат", "date"),
]
WORDS = {"city", "enterprise", "full_name"}  # відповідь словами, решта полів містить цифри
ENDING = r"(?:[аеиіоуюя]|і[їюя]|ів|ом|ою|ок|ку|ки|ання)?"  # «телефон», «телефону», але не «Телефонна»
# «місто має бути Одеса», «місто краще Одеса»: ці слова не частина назви, коли стоять одразу після назви поля
IS = (r"(?:(?:має|мало|мав|мала|мусить|повин\w+)\s+бути|(?:нехай|хай)(?:\s+буде)?|буде|це|краще|тепер|називається|зветься"
      r"|is(?:\s+(?:called|named))?|(?:will|should|must)\s+be|has\s+(?:to|на)\s+be)")
FIELD_IS = re.compile(rf"((?:{'|'.join(pattern for pattern, _ in KEYWORDS)})(?-i:[а-яіїєґ'’ʼ\s-]{{0,60}}?))\s+{IS}\s", re.I)
CONFIRM = r"генеруй|\bзавантаж\w*|\bскача\w*|\bфайл\b|\bок\b|\bok\b|\bтак\b|вірно|правильно|підтверджую|згоден|згодна"
CHANGE = r"\b(?:(?:змін|замін|виправ|онов|постав)\w*|change|set|update|replace)\b"
TO = r"(?<!\S)(?:на|to)(?!\S)"
REFUSE = r"\bне\b|\bні\b|змін|замін|виправ|помил"
# Пояснення до назв полів у підсумку: користувач може скопіювати назву разом із ними
HINTS = r"\s*\((?:в\s\w+\sвідмінку|8 цифр|1-31)\)|,\s*де укладається договір|,\s*без форми власності й лапок|\sз\sіндексом"
UNKNOWN = r"\bне\s+(?:знаю|пам)"
FILLER = r"^(?:(?:в\s+особі|піб|директор\w*|поштова|адрес[аиу]|індекс|назва|підприємство|місто|дата|це|та|і|й|а)(?!\w)|[\s:—–.-])+"
GREETING = r"(?:hello|hi|hey|thanks|thank\s+you|good\s+(?:morning|afternoon|evening|day))"
# Відповідь англійською: службові слова зводимо до українських, далі працюють ті самі правила. Порядок важливий.
ENGLISH = [(re.compile(rf"\b(?:{en})\b", re.I), uk) for en, uk in (
    (r"(?:моя|моє|мій|наш[аеі]?|my|our)\s+(?=компані|фірм|підприємств|назв|міст|company|city)", ""),
    (r"please\s+|будь\s+ласка|(?:can|could)\s+you\s+|i\s+want\s+to\s+", ""),
    (r"yes|okay|all\s+good", "так"), (r"generate|download", "генеруй"), (r"no|not|don['’]t", "не"),
    (r"i\s+don['’]t\s+know", "не знаю"),
    (r"(?:change|set|update|replace)(?:\s+the)?", "зміни"),
    (r"(?:the\s+)?(?:customer|client)(?:['’]?s)?", "замовника"), (r"(?:the\s+)?(?:contractor|performer)(?:['’]?s)?", "виконавця"),
    (r"(?:the\s+)?(?:company\s+|tax\s+)code", "код"), (r"(?:the\s+)?(?:phone(?:\s+number)?|telephone)", "телефон"),
    (r"(?:the\s+)?(?:bank\s+)?account(?:\s+number)?", "рахунок"), (r"(?:the\s+)?(?:postal\s+)?address", "адреса"),
    (r"limited\s+liability\s+company", "LLC"), (r"joint[\s-]stock\s+company", "JSC"), (r"sole\s+(?:trader|proprietor)", "ФОП"),
    (r"(?:state|municipal)\s+(?:enterprise|company)", "державне підприємство"), (r"(?:the\s+)?private\s+(?:enterprise|company)", "ПП"),
    (r"(?:the\s+)?company(?:\s+name)?", "підприємство"), (r"(?:the\s+)?(?:director(?:['’]s\s+name)?|(?:full\s+)?name)", "ПІБ"),
    (r"(?:the\s+)?city", "місто"), (r"(?:the\s+)?(?:contract\s+|validity\s+)?(?:period|term|duration)", "строк"),
    (r"(?:the\s+)?(?:contract\s+)?date", "дата"), (r"(?:the\s+)?(?:day\s+(?:when\s+)?)?(?:the\s+)?act(?:\s+is\s+signed)?", "акт"),
    (r"to\s+pay|for\s+payment", "на оплату"), (r"payment", "оплата"),
    (r"days?", "днів"), (r"months?", "місяців"), (r"1\s+year|one\s+year", "1 рік"), (r"years", "роки"),
    (r"(\d+)(?:st|nd|rd|th)", r"\1 числа"), (r"and", "та"), (r"or", "чи"), (r"but", "а"), (r"to", "на"),
)]
# «дата не 15.01.2027, а 20.01.2027»: потрібне друге. Слова в лапках не чіпаємо
NOT_THIS = re.compile(rf"({QUOTED})|\bне\s+(?:{QUOTED}|[^,;!\n«„“\"])+?,?\s+а\s+", re.I)
TAIL = r"[\s,;—–-]+(?:(?-i:[увз]|із|зі)|та|і|й|а|піб|(?:поштова\s+)?адрес[аиу])?$"


def _translate(text):
    """Назви в лапках не чіпаємо: «Good Company» лишається собою. «City: Hello» теж: чому це не місто, пояснює validation.py."""
    text = re.sub(rf"^\s*{GREETING}\s*[!.]\s*", "", text, flags=re.I)
    parts = re.split(r"([«„“\"].+?[»”“\"])", ukrainian_date(text))
    for pattern, uk in [*ENGLISH, (FIELD_IS, r"\1: ")]:
        parts[::2] = [pattern.sub(uk, part) for part in parts[::2]]
    return NOT_THIS.sub(lambda m: m[1] or "", "".join(parts))


def _like_a_name(value):
    """Іменник із великої літери або ім'я з по батькові. Решта слів без підпису схожа на звичайну фразу. «У Львові» виправить validation.py."""
    return all(w[0].isupper() for w in re.findall(r"[^\W\d_][\w'’ʼ.-]*", re.sub(r"^[ву]\s+", "", value))) or re.search(r"(?:вич|вича|вн[аи])$", value, re.I)


def _clean(text):
    text = re.sub(FILLER, "", text.strip(" ,;:—–-"), flags=re.I)
    return "" if re.fullmatch(SMALLTALK, text, re.I) else re.sub(TAIL, "", text, flags=re.I)


def _party(text):
    """Про чиї дані слово або назва поля: customer, performer чи None, якщо сторони не названо."""
    named = re.search(r"(customer|замовни)|performer|виконав", text, re.I)
    return named and ("customer" if named[1] else "performer")


def _other_field(text, fields):
    """
    Чи названо поле, про яке зараз не питають: «Телефон виконавця: …» у відповідь на запитання про коди.
    Самого слова «номер» замало, а назву міста чи підприємства можна сплутати лише з іншою відповіддю словами.
    """
    named = {kind for pattern, kind in KEYWORDS if re.search(rf"(?<!\w)(?!номер)(?:{pattern}){ENDING}(?!\w)", text, re.I)}
    if not any(kind in f for kind in WORDS for f in fields):
        named -= WORDS
    return any(not any(kind in f for f in fields) for kind in named)


def _split(kind, text):
    """Ділить відповідь на значення двох сторін."""
    if kind in PARTY_PATTERNS:
        return [m[0].strip(" -") for m in re.finditer(PARTY_PATTERNS[kind], text, re.I)]
    text = re.sub(rf"\(?{PARTY}\)?", ";", text, flags=re.I)
    if kind == "full_name":
        parts = [p for p in map(_clean, re.split(r"[;,\n]|\s(?:та|і|й)\s", text)) if p]
        if any(re.search(rf"\d|{PHRASE}", p, re.I) for p in parts):
            return []
        return parts if len({" " in p for p in parts}) < 2 else []  # «Іваненка, Петренко Петро»: де чиє ім'я, не видно
    parts = [p for p in map(_clean, re.split(r"[;\n]", text)) if p]
    if len(parts) == 1 and any(len(re.findall(mark, parts[0], re.I)) > 1 for mark in (INDEX, r"\bм\.")):
        # Дві адреси без крапки з комою: межу видно, лише коли кожна починається або кожна закінчується індексом
        address = rf"{INDEX}.+?(?={INDEX}|$)" if re.match(INDEX, parts[0]) else rf".+?{INDEX}"
        found = re.findall(address, parts[0])
        parts = [_clean(p) for p in found] if len(found) > 1 and "".join(found) == parts[0] else []
    # Сам індекс ще не адреса, а без номера будинку чи індексу це може бути будь-який текст
    return [] if any(re.fullmatch(rf"{INDEX}|\D*", p) or re.search(PHRASE, p, re.I) for p in parts) else parts


def _assign(values, fields, filled):
    """Значення без підписів розходяться по полях за порядком, якщо зрозуміло, які саме поля мались на увазі."""
    if len(values) != len(fields):
        fields = [f for f in fields if f not in filled]
    return dict(zip(fields, values)) if len(values) <= len(fields) else {}


def _extract_parties(kind, text, fields, filled):
    values = _split(kind, text)
    labels = [_party(m[0]) for m in re.finditer(PARTY, text, re.I)]
    if labels:
        by_party = {_party(f): f for f in fields}
        if len(labels) != len(values) or len(set(labels)) != len(labels) or not set(labels) <= set(by_party):
            return {}
        return {by_party[label]: value for label, value in zip(labels, values)}
    return _assign(values, fields, filled)


def extract(text: str, fields: list[str], filled=None) -> dict:
    """
    Значення для полів fields, які вдалося впевнено знайти в тексті. filled: поля, на які вже відповіли.
    На етапі перевірки його немає: там поле вже названо, і чужі підписи не заважають.
    """
    if len(fields) == 1 and fields[0] not in FIELD_METADATA:
        return {fields[0]: text.strip()}  # поле власного шаблону: одне запитання, одна відповідь
    collecting, filled = filled is not None, filled or ()
    if re.search(UNKNOWN, text, re.I) or collecting and re.fullmatch(rf"\W*{GREETING}\W*", text, re.I):
        return {}
    text = re.sub(HINTS, "", _translate(text), flags=re.I)
    for _, kind in KEYWORDS:
        if fields and all(kind in f and _party(f) for f in fields):
            if collecting and _other_field(text, fields):
                return {}
            if kind == "full_name" and re.search(r"\bвиконав", text, re.I):  # «директор …, виконавець …»: директор лише в замовника
                text = re.sub(r"(?:\bзамовни\w*[\s:,—–-]*)?(?:\bв\s+особі\s+)?\bдиректор\w*(?:\s+замовни\w*)?", "замовника ", text, flags=re.I)
            values = _extract_parties(kind, text, fields, filled)
            surely = not collecting or kind != "full_name" or len(values) > 1 or all(map(_like_a_name, values.values()))
            # «ПІБ виконавця наче Сидоренко Сидір»: мала літера перед великими видає зайве слово
            stray = kind == "full_name" and any(re.match(r"[а-яіїєґ].*\s[А-ЯІЇЄҐ][а-яіїєґ]", v) for v in values.values())
            return values if surely and not stray else {}

    found, rest = {}, text

    def take(field, pattern):
        nonlocal rest
        if field in fields and field not in found and (m := re.search(pattern, rest, re.I)):
            words = m.groupdict().get("words") or ""  # назву в лапках беремо будь-яку
            if re.search(PHRASE, words, re.I) or field == "enterprise" and re.match(r"[а-яіїєґ].*\s[А-ЯІЇЄҐ]", words):  # «назва десь Зоря»: мала літера перед великою видає зайве слово
                return
            found[field] = re.sub(TAIL, "", next((g for g in m.groups() if g), m[0]).strip(), flags=re.I)
            rest = rest[:m.start()] + ";" + rest[m.end():]

    def guess(candidates, values):
        if not (collecting and _other_field(rest, fields)):
            found.update(_assign(values, [f for f in candidates if f in fields and f not in found], filled))

    take("date", rf"(?:{LABELS['date']}[^\d,;\n]*)?({DATE})")
    rest = re.sub(rf"{DATE}|(?<!\d)\d{{4,}}\s*р(?:ок\w*|\.)", ";", rest, flags=re.I)  # зайва дата не є ні числом, ні строком

    company = rf"(?:(?:{LABELS['enterprise']}){AFTER_LABEL})"
    take("enterprise", NAME_AND_FORM)
    take("enterprise", rf"([«„“\"]?{FORM}\s*(?=[^\s,;])(?:{QUOTED}|[^,;\n«„“\"])+)")  # чому ТОВ не підходить, пояснює validation.py
    # Місто теж буває в лапках: «Тарту» не відмінюється. Без підпису це місто, коли в лапках дві відповіді поспіль або назву вже видно
    take("city", rf"(?:{LABELS['city']}){AFTER_LABEL}({QUOTED})")
    named = rf"{company}++(?!{PARTY})(?-i:[А-ЯІЇЄҐA-Z])"  # «підприємство Зоря, «Тарту»»
    only_city = "city" not in filled and (re.search(named, rest, re.I) or "enterprise" in filled and not re.search(LABELS["enterprise"], rest, re.I))
    take("city", rf"(?:^|(?<=[,;!\n]))\s*({QUOTED})\s*" + (r"(?=[,;!\n]|$)" if only_city else rf"(?:[,;\n]|\s(?:та|і|й|[–—-])\s)\s*(?={company}?{QUOTED})"))
    take("enterprise", rf"{company}({BEFORE_QUOTES})")
    if m := re.search(rf"(?:^|(?<=[,;!\n]))\s*{BEFORE_QUOTES}", rest, re.I):
        # «Львів "Ромашка"» це місто й назва, якщо міста ще немає ні тут, ні в попередніх відповідях
        others = rest[:m.start()] + ";" + rest[m.end():]
        if ("city" not in fields or {"city"} & {*found, *filled} or re.search(LABELS["city"], rest, re.I) or re.match(BUSINESS, m["before"], re.I)
                or any(_like_a_name(w) for w in map(_clean, re.split(r"[,;!\n]", others)) if re.search(r"[^\W\d]", w))):
            take("enterprise", re.escape(m[0].strip()))
        elif place := re.fullmatch(r"(.+?)\s+(?:та|і|й|[–—-])", m["before"]):  # «Львів і «Калина»»: дві відповіді
            rest = rest[:m.start()] + ";" + place[1] + ";" + rest[m.end("before"):]
        elif re.search(r"(?<!^[увУВ])\s(?-i:[А-ЯІЇЄҐ])", m["before"]):
            rest = others  # «Львів Торговий дім "Ромашка"»: де закінчується місто й починається назва, без коми не видно
        elif re.search(r"\s(?-i:[а-яіїєґ])", m["before"]):
            take("enterprise", re.escape(m[0].strip()))
    take("enterprise", rf"(?:{company}|\b(?:компані|фірм)\w*\s*)*+(?:«((?:[^«»]|«[^«»]*»)+)»|[«„“\"](.+?)[»”“\"]|(?<!\w)'(.+?)'(?!\w))")
    if collecting:  # «м. Львів» з адреси сторони ще не місто укладення
        rest = re.sub(r"\bадрес\w*\s[^;\n]*", "адреса;", rest, flags=re.I)
    take("enterprise", rf"{company}++{VALUE}")
    take("city", rf"(?:{LABELS['city']}){AFTER_LABEL}{VALUE}")
    take("enterprise", rf"{company}++{VALUE}")  # «підприємство Калина місто Київ»: межу видно лише тепер
    take("enterprise", rf"(?:^|(?<=[,;!\n]))\s*(?P<words>(?=(?-i:[А-ЯІЇЄҐ]))(?:{BUSINESS}|[^,;!\n]*\b(?:компані|фірм)\w*)\s+(?:(?!{BASIC})[^,;!\n])+)(?=[,;!\n]|$)")  # «Кафе Ранок, Львів»

    # Решту розкладаємо за порядком, але не тоді, коли лишився підпис: значення при ньому не розпізнано
    words = [w for w in map(_clean, re.split(r"[;,!\n]", rest)) if w and not (collecting and re.fullmatch(GREETING, w, re.I))]
    greeted = any(re.fullmatch(rf"{SMALLTALK}|\W*{GREETING}\W*", part, re.I) for part in re.split(r"[;,\n]", rest))  # «Привіт, Калина, 15.01.2027»: чого бракує, не видно
    unclear = any(re.search(PHRASE, w, re.I) or not re.search(r"[^\W\d]", w) for w in words) or ":" in "".join(words)
    if not unclear and not any(re.search(LABELS[f], rest, re.I) for f in ("city", "enterprise", "date") if f not in found):
        empty = [f for f in ("city", "enterprise") if f in fields and f not in found and f not in filled]
        if greeted and "date" in found and len(words) < len(empty):
            pass
        elif not collecting or all(map(_like_a_name, words)) or len(words) == len(empty) > 1 and re.match("[а-яіїєґ]", words[0]):
            guess(["city", "enterprise"], sorted(words, key=lambda w: not re.match(r"(?-i:[ув])\s", w)))  # «Калина, у Львові»

    rest = re.sub(rf"{NUMBER}\s*[–-]\s*\d+", ";", rest)  # «5-7 днів»: котре з двох, не вгадуємо
    take("contract_validity_period", PERIOD)
    take("date_act_signed", rf"({NUMBER})[^\d,;\n]{{0,4}}\s*числ\w*")
    gap = rf"(?:(?!{TERMS})[^\d,;\n])*"
    for field in ("money_transfer_deadline", "date_act_signed"):
        take(field, rf"({NUMBER}{KIND})(?:{DAYS})?\s+(?:на\s+)?(?:{LABELS[field]})(?!{gap}\d)")  # «5 днів на оплату»
        take(field, rf"(?:{LABELS[field]}){gap}(\d+{KIND})")  # «оплата: 5 днів»
    take("contract_validity_period", rf"(?:{LABELS['contract_validity_period']}){gap}(\d+{DAYS})")
    if "money_transfer_deadline" in fields and "money_transfer_deadline" not in filled:
        take("money_transfer_deadline", rf"({NUMBER}{KIND}){DAYS}")
    take("contract_validity_period", rf"{NUMBER}{DAYS}")

    if len(fields) == 1 or not re.search(TERMS, rest, re.I):
        guess(["date_act_signed", "money_transfer_deadline"], re.findall(rf"\d+{KIND}", rest))

    if " " in re.sub(r"^[ув]\s+", "", found.get("city", ""), flags=re.I) and re.search(rf"{re.escape(found['city'])}[^\S\n]*(?:[«„“\"]|{FORM})", text, re.I):
        del found["city"]  # «Львів Кафе «Ранок»»: де закінчується місто й починається назва, без коми не видно
        if not re.search(FORM, found.get("enterprise", ""), re.I):
            found.pop("enterprise", None)
    if re.search(r"\b(?:чи|або)\b", found.get("enterprise", ""), re.I) and not re.search(QUOTED, text):
        del found["enterprise"]  # «Калина чи Зоря»: дві назви. Одну з таким словом людина бере в лапки
    if period := found.get("contract_validity_period"):
        found["contract_validity_period"] = genitive(period)
    return found


EXAMPLES = {field: answer for group in FIELD_GROUPS["nadannya_poslug"] for field, answer in zip(group["fields"], group["example"])}


def _ask_again(text, fields):
    examples = "; ".join(EXAMPLES[f] for f in fields if f in EXAMPLES)
    question = "?" in text
    return {"action": "chat", "message": {
        "uk": ("Демо працює за простими правилами, без мовної моделі, тому на запитання не відповідає. " if question
               else "Не вдалося розпізнати відповідь. Демо працює за простими правилами, без мовної моделі. ")
              + (f"Напишіть так: {examples}." if examples else "Напишіть лише значення, без запитань.")
              + " Попередню відповідь можна змінити в самому договорі: натисніть на неї.",
        "en": ("The demo follows simple rules, without a language model, so it cannot answer questions. " if question
               else "I could not read this answer. The demo follows simple rules, without a language model. ")
              + (f"Write it like this: {examples}." if examples else "Write the value only, without questions.")
              + " To change an earlier answer, click it in the contract."}}


def collect(text: str, fields: list[str], filled) -> dict:
    before, simple = [f for f in filled if f not in fields], _translate(text).strip()
    if re.match(CHANGE, simple, re.I) and (_named_field(text, before)[0] or _described_field(simple, before)[0]):
        reply = review(text, before)  # виправлення попередньої відповіді посеред розмови
        return reply if reply["action"] == "update" else _ask_again(text, fields)
    found = {} if "?" in text else extract(text, fields, filled)
    return {"action": "extract", "fields": found} if found else _ask_again(text, fields)


def _review_help(all_fields):
    if set(all_fields) == set(FIELD_METADATA):
        uk = "напишіть, що змінити. Наприклад: «Зміни дату на 20 січня 2027 року» або «Телефон замовника +380 00 000 00 03»."
        en = "say what to change. For example: “Change the date to January 20, 2027”."
    else:  # у власному шаблоні поля відомі лише за назвами
        names = ", ".join(f.replace("_", " ") for f in all_fields)
        uk = f"«Зміни <назва поля> на <нове значення>». Назви полів: {names}."
        en = f"write “Change <field> to <new value>”. Fields: {names}."
    return {"action": "chat", "message": {"uk": f"Договір заповнено: завантажте його або {uk}", "en": f"The contract is filled in. Download it, or {en}"}}


def _new_value(text, change):
    """
    Нове значення з тексту після назви поля: «на 7», «з 5 на 7» або «: 7». None, якщо ні «на», ні
    двокрапки немає. Порожньо, якщо незрозуміло, котре «на» стоїть перед новим значенням.
    """
    for m in re.finditer(rf"{TO}|:", text, re.I):
        name = re.sub(rf"\([^)]*\)|{PARTY}", "", text[:m.start()], flags=re.I)
        old = re.search(r"\d|\b(?:з|із|зі)\s|\b[А-ЯІЇЄҐ][а-яіїєґ]", name)  # між назвою і «на» вже є якесь значення
        new = text[m.end():].strip()
        if not old:
            return new
        if change and m[0] != ":":
            return "" if re.search(TO, new, re.I) else new
    return None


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
    value = _new_value(after, re.search(CHANGE, before, re.I))
    if value is None:
        value = re.sub(rf"^(?:[\s=—–-]|(?<=\s){IS}\s)+", "", after).strip()
    if any(re.search(rf"(?<!\w){name}\s+на\s", value, re.I) for name in names.values()):
        value = ""  # два поля в одному реченні
    return field, value


def _described_field(text, all_fields):
    """
    Поля вбудованого шаблону, названі українським словом, і нове значення. Полів кілька, якщо не сказано, чиї це дані.
    Чуже поле з власного шаблону вгадувати не можна: «ПІБ» може бути ім'ям будь-якої зі сторін.
    """
    text = re.sub(HINTS, "", text, flags=re.I)
    text = re.sub(r"(\b(?:дн|строк|термін)\w*)\s+на\s+(?=оплат|переказ|перерахув)", r"\1 ", text, flags=re.I)  # «днів на оплату»
    name = re.split(rf"{TO}|:", text, maxsplit=1, flags=re.I)[0]  # слова з нового значення поля не називають
    pattern, kind = next(((p, k) for p, k in KEYWORDS if re.search(p, name, re.I)), (None, None))
    parties = {_party(m[0]) for m in re.finditer(PARTY, text, re.I)}
    fields = [f for f in all_fields if kind and f in FIELD_METADATA and (f == kind or (kind != "date" and kind in f))
              and (not parties or _party(f) in parties | {None})]
    if not fields:
        return [], None
    label = re.search(rf"(?:(?:{pattern})[\w'’ʼ]*(?:[\s,]+(?:(?:та|і|й|по)\s+)*)?)+", text, re.I)
    value = _new_value(text[label.end():], re.search(CHANGE, text, re.I))
    if value is None:  # «ПІБ виконавця Сидоренко Сидір». Решту значень extract сам знайде в цілому реченні
        value = text[label.end():] if kind in ("full_name", "postal_address_and_zip_code") else text
    if re.search(rf"(?:{'|'.join(p for p, _ in KEYWORDS)})\w*(?:\s+{PARTY})?\s+на\s", value, re.I):
        value = ""  # два поля в одному реченні
    return fields, value


def review(text: str, all_fields: list[str]) -> dict:
    """Фінальна перевірка: підтвердження або зміна одного поля."""
    if "?" in text:
        return _review_help(all_fields)
    field, value = _named_field(text, all_fields)
    if not field:
        text = _translate(text)
        if (re.search(CONFIRM, text, re.I) and not re.search(REFUSE, text, re.I)
                and not any(re.search(pattern, text, re.I) for pattern, _ in KEYWORDS)):
            return {"action": "generate", "message": {"uk": "Створюю документ.", "en": "Making the document."}}
        fields, value = _described_field(text, all_fields)
        if len(fields) > 1:
            return {"action": "chat", "message": {
                "uk": "Уточніть, будь ласка: дані замовника чи виконавця?",
                "en": "Whose data is it: the customer's (замовника) or the contractor's (виконавця)?"}}
        field = fields[0] if fields else None

    if not value:
        return _review_help(all_fields)
    title = get_title(field)
    if field == "enterprise" and re.search(r"(?<!\w)на\s+[^«„“\"]*[ую]\W*$", text, re.I):  # «на Калину»: відмінок назви знає лише людина
        return {"action": "chat", "message": {
            "uk": "Напишіть назву в лапках точно так, як вона має стояти в договорі. Наприклад: підприємство «Калина».",
            "en": "Write the name in quotation marks exactly as it should appear in the contract. For example: company «Калина»."}}
    found = extract(value, [field])
    if not found:  # значення без назви поля на цьому етапі не впізнати, тому просимо все одним реченням
        return {"action": "chat", "message": {
            "uk": f"Не вдалося розпізнати нове значення. Напишіть назву поля і значення разом, наприклад: {title['uk']} {EXAMPLES[field]}",
            "en": f"I could not read the new value. Write the field and the value together, for example: {title['en']} {EXAMPLES[field]}"}}
    return {"action": "update", "fields": found, "message": {"uk": f"Змінюю: {title['uk']}.", "en": f"Changing: {title['en']}."}}
