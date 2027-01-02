import itertools
import time

import pytest

import demo
import field_groups
from validation import normalize_answers

GROUPS = {g["id"]: g for g in field_groups.FIELD_GROUPS["nadannya_poslug"]}
ALL = field_groups.get_all_required_fields("nadannya_poslug")
IBAN = "UA" + "0" * 26


def joined(answers):
    """Приклад одним повідомленням, як його надсилає інтерфейс: адреси самі містять коми."""
    return ("; " if any("," in a for a in answers) else ", ").join(answers)


def collect(group, text, filled=()):
    return demo.extract(text, GROUPS[group]["fields"], filled)


@pytest.mark.parametrize("group", GROUPS.values(), ids=GROUPS)
def test_the_example_of_every_group_fills_every_field_that_is_still_empty(group):
    for size in range(1, len(group["fields"]) + 1):
        for missing in itertools.combinations(group["fields"], size):
            answers = [a for f, a in zip(group["fields"], group["example"]) if f in missing]
            found = demo.collect(joined(answers), group["fields"], [f for f in ALL if f not in missing]).get("fields", {})
            assert set(found) == set(missing), missing
            clean, errors = normalize_answers("nadannya_poslug", found)
            assert set(clean) == set(missing) and not errors


@pytest.mark.parametrize("text", [
    "Hello", "hi", "Thank you", "учора", "вчора", "Good morning", "ок", "what is this", "Change the city to Kyiv", "12345 !!!", "замовник хоче знати ціну",
])
@pytest.mark.parametrize("group", GROUPS)
def test_greeting_command_or_stray_word_never_reaches_the_contract(group, text):
    fields = GROUPS[group]["fields"]
    for filled in [(), *([f for f in ALL if f != missing] for missing in fields)]:
        found = demo.collect(text, fields, [f for f in filled if f != "city"]).get("fields", {})
        assert not normalize_answers("nadannya_poslug", found)[0], (filled, found)


@pytest.mark.parametrize("group, text, fields", [
    ("basic_info", "City: Львів, company: Калина, date: January 15, 2027", {"city": "Львів", "enterprise": "Калина", "date": "15 січня 2027 року"}),
    ("basic_info", "Львів, «Good Company», 2027-01-15", {"city": "Львів", "enterprise": "Good Company", "date": "15.01.2027"}),
    ("phones", "contractor 0990000002, customer 0990000001", {"customer_phone_number": "0990000001", "performer_phone_number": "0990000002"}),
    ("terms", "the 10th, 5 days, 1 year", {"date_act_signed": "10", "money_transfer_deadline": "5", "contract_validity_period": "1 року"}),
])
def test_simple_answer_in_english(group, text, fields):
    assert collect(group, text) == fields


@pytest.mark.parametrize("text, fields", [
    ("Change the date to January 20, 2027", {"date": "20 січня 2027 року"}),
    ("change the date to 20th of January 2027", {"date": "20 січня 2027 року"}),
    ("Set date to 2027-01-20", {"date": "20.01.2027"}),
    ("Please change the city to Одеса", {"city": "Одеса"}),
    ("Change the customer's phone to 0990000003", {"customer_phone_number": "0990000003"}),
    ("change the contractor's name to Сидоренко Сидір", {"full_name_performer": "Сидоренко Сидір"}),
    ("Change the company to Калина", {"enterprise": "Калина"}),
    ("Change the days to pay to 7", {"money_transfer_deadline": "7"}),
    ("Change the contract period to 2 years", {"contract_validity_period": "2 років"}),
])
def test_review_understands_a_simple_command_in_english(text, fields):
    assert demo.review(text, ALL).get("fields") == fields


def test_earlier_answer_can_be_corrected_in_the_middle_of_the_dialogue():
    for text in ("Зміни місто на Одеса", "Change the city to Одеса"):
        assert demo.collect(text, GROUPS["names"]["fields"], ["city", "enterprise", "date"])["fields"] == {"city": "Одеса"}


def saved(reply):
    """Що справді потрапить у договір, і з яких полів людина побачить помилку."""
    clean, errors = normalize_answers("nadannya_poslug", reply.get("fields", {}))
    return clean, [e["field"] for e in errors]


@pytest.mark.parametrize("text, clean, wrong", [
    ("City: Hello", {}, ["city"]),
    ("Hello, Калина, 15.01.2027", {"date": "15.01.2027"}, []),  # місто це чи назва, не видно: так само, як після «Привіт»
    ("Hello, «Вигадана Ромашка», 15.01.2027", {"enterprise": "Вигадана Ромашка", "date": "15.01.2027"}, []),
    ("Hello, м. Львів, 15.01.2027", {"city": "Львів", "date": "15.01.2027"}, []),
    ("Hello, Львів, Калина, 15.01.2027", {"city": "Львів", "enterprise": "Калина", "date": "15.01.2027"}, []),
    ("Hello! Львів, Калина, 15.01.2027", {"city": "Львів", "enterprise": "Калина", "date": "15.01.2027"}, []),
    ("в Одесі, Калина, 15.01.2027", {"enterprise": "Калина", "date": "15.01.2027"}, ["city"]),
    ("у Львові, «Калина»", {"enterprise": "Калина"}, ["city"]),
    ("місто має бути Одеса, назва буде Калина", {"city": "Одеса", "enterprise": "Калина"}, []),
    ("м. Львів, ТОВ «Дуже Довга Назва», 15 січня 2027 року", {"city": "Львів", "date": "15 січня 2027 року"}, ["enterprise"]),
    ("Львів, ФОП Петренко, 15.01.2027", {"city": "Львів", "date": "15.01.2027"}, ["enterprise"]),
    ("Державне підприємство «Калина», Львів", {"city": "Львів"}, ["enterprise"]),
    ("Торговий дім \"Ромашка\", Львів, 15.01.2027", {"city": "Львів", "enterprise": "Торговий дім \"Ромашка\"", "date": "15.01.2027"}, []),
    ("ПП Торговий дім «Ромашка», Львів", {"city": "Львів", "enterprise": "Торговий дім «Ромашка»"}, []),
    ("місто Кривий Ріг, ПП «Торговий дім \"Ромашка\"»", {"city": "Кривий Ріг", "enterprise": "Торговий дім \"Ромашка\""}, []),
    ("Київ, 15.01.2027, «ТОВ Зоря»", {"city": "Київ", "date": "15.01.2027"}, ["enterprise"]),
    ("Торговий дім \"Ромашка\"", {"enterprise": "Торговий дім \"Ромашка\""}, []),
    ("Львів \"Ромашка\"", {"city": "Львів", "enterprise": "Ромашка"}, []),
    ("Компанія «Калина», Львів", {"city": "Львів", "enterprise": "Калина"}, []),
    ("Львів, «Калина» ТОВ, 15.01.2027", {"city": "Львів", "date": "15.01.2027"}, ["enterprise"]),
    ("«Калина» ТОВ", {}, ["enterprise"]),
    ("місто Львів «Калина» ТОВ", {"city": "Львів"}, ["enterprise"]),
    ("Калина (ТОВ), Львів", {"city": "Львів"}, ["enterprise"]),
    ("Львів, «Калина», ФОП", {"city": "Львів"}, ["enterprise"]),
    ("Калина ТОВ у Львові", {}, ["enterprise", "city"]),
    ("Кафе «Ранок» АТ, Львів", {"city": "Львів"}, ["enterprise"]),
    ("Т.О.В. «Калина», Львів", {"city": "Львів"}, ["enterprise"]),
    ("КНП «Лікарня», Львів", {"city": "Львів"}, ["enterprise"]),
    ("комунальне некомерційне підприємство «Лікарня №1»", {}, ["enterprise"]),
    ("Приватне акціонерне товариство «Зоря»", {}, ["enterprise"]),
    ("limited liability company «Kalyna», Львів", {"city": "Львів"}, ["enterprise"]),
    ("private enterprise «Калина», Львів", {"city": "Львів", "enterprise": "Калина"}, []),
    ("Місто: Привіт", {}, ["city"]),
    ("місто: Дякую", {}, ["city"]),
    ("Привіт, Калина, 15.01.2027", {"date": "15.01.2027"}, []),
    ("Добрий день, Львів, Калина, 15.01.2027", {"city": "Львів", "enterprise": "Калина", "date": "15.01.2027"}, []),
    ("місто Львів чи Київ", {}, ["city"]),
    ("City: Львів or Київ", {}, ["city"]),
    ("Львів чи Київ", {}, []),
    ("назва Калина чи Зоря, місто Львів", {"city": "Львів"}, []),
    ("підприємство називається Калина, місто Львів", {"city": "Львів", "enterprise": "Калина"}, []),
    ("місто зветься Львів, називається Калина", {"city": "Львів", "enterprise": "Калина"}, []),
    ("The company is called Калина, the city is Львів", {"city": "Львів", "enterprise": "Калина"}, []),
    ("місто Львів Кафе «Ранок»", {}, []),
    ("Львів Торговий дім \"Ромашка\", 15.01.2027", {"date": "15.01.2027"}, []),
    ("Львів, Торговий дім \"Ромашка\"", {"city": "Львів", "enterprise": "Торговий дім \"Ромашка\""}, []),
    ("у Львові «Калина»", {"enterprise": "Калина"}, ["city"]),
    ("Калина, у Львові, 15.01.2027", {"enterprise": "Калина", "date": "15.01.2027"}, ["city"]),
    ("Кафе «Ранок»", {"enterprise": "Кафе «Ранок»"}, []),
    ("Моя фірма «Калина»", {"enterprise": "Калина"}, []),
    ("Компанія Калина, Львів", {"city": "Львів", "enterprise": "Калина"}, []),
    ("Транспортна компанія Калина, Львів", {"city": "Львів", "enterprise": "Транспортна компанія Калина"}, []),
    ("Кафе Ранок, Львів, 15.01.2027", {"city": "Львів", "enterprise": "Кафе Ранок", "date": "15.01.2027"}, []),
    ("Кафе Ранок місто Львів", {"city": "Львів", "enterprise": "Кафе Ранок"}, []),
    ("Our company is «Калина», our city is Львів", {"city": "Львів", "enterprise": "Калина"}, []),
    ("Черкасах, «Калина»", {"enterprise": "Калина"}, ["city"]),
    ("«Пекарі», «Калина»", {"city": "Пекарі", "enterprise": "Калина"}, []),
    ("місто «Пекарі», ПП «Калина»", {"city": "Пекарі", "enterprise": "Калина"}, []),
    ("підприємство Калина, «Тарту»", {"city": "Тарту", "enterprise": "Калина"}, []),
])
def test_basic_info_is_saved_right_or_explained(text, clean, wrong):
    """Значення не зсуваються в чуже поле, а частина назви не губиться мовчки."""
    assert saved(demo.collect(text, GROUPS["basic_info"]["fields"], ())) == (clean, wrong)


@pytest.mark.parametrize("text, clean, wrong", [
    ("зміни місто на Одесу", {"city": "Одеса"}, []),
    ("зміни місто з Києва на Білу Церкву", {"city": "Біла Церква"}, []),
    ("Зміни місто на Одесу, будь ласка", {"city": "Одеса"}, []),
    ("Change the city to Одесу", {"city": "Одеса"}, []),
    ("місто має бути Одеса", {"city": "Одеса"}, []),
    ("місто буде Одеса", {"city": "Одеса"}, []),
    ("місто це Одеса", {"city": "Одеса"}, []),
    ("зміни місто на Львові", {}, ["city"]),
    ("City: Hello", {}, ["city"]),
    ("ПІБ виконавця має бути Сидоренко Сидір", {"full_name_performer": "Сидоренко Сидір"}, []),
    ("підприємство має бути ТОВ Калина", {}, ["enterprise"]),
    ("підприємство «Це буде кава»", {"enterprise": "Це буде кава"}, []),
    ("зміни підприємство на «Калину»", {"enterprise": "Калину"}, []),
    ("зміни строк оплати на 1", {"money_transfer_deadline": "1 дня"}, []),
    ("зміни строк оплати на 2 тижні", {}, ["money_transfer_deadline"]),
    ("зміни строк оплати на 10 робочих днів", {"money_transfer_deadline": "10 робочих днів"}, []),
    ("зміни назву на «Зоря» ТОВ", {}, ["enterprise"]),
    ("назва Зоря ТОВ", {}, ["enterprise"]),
    ("зміни місто на Нью-Йорк", {"city": "Нью-Йорк"}, []),
    ("зміни місто на Тарту", {"city": "Тарту"}, []),
    ("зміни місто на «Турку»", {"city": "Турку"}, []),
    ("зміни місто на Одесі", {}, ["city"]),
    ("місто повинно бути Одеса", {"city": "Одеса"}, []),
    ("місто мало бути Одеса", {"city": "Одеса"}, []),
    ("місто краще Одеса", {"city": "Одеса"}, []),
    ("місто десь Одеса", {}, ["city"]),
    ("The city must be Одеса", {"city": "Одеса"}, []),
    ("назва повинна бути Зоря", {"enterprise": "Зоря"}, []),
    ("підприємство Життя краще разом", {"enterprise": "Життя краще разом"}, []),
    ("ПІБ виконавця повинно бути Сидоренко Сидір", {"full_name_performer": "Сидоренко Сидір"}, []),
    ("ПІБ виконавця мабуть Сидоренко Сидір", {}, []),
    ("зміни місто на Львів чи Київ", {}, ["city"]),
    ("зміни назву на Калина чи Зоря", {}, []),
    ("зміни назву на «Все або нічого»", {"enterprise": "Все або нічого"}, []),
    ("зміни назву на Кафе «Ранок»", {"enterprise": "Кафе «Ранок»"}, []),
    ("зміни назву на Готель \"Люкс\"", {"enterprise": "Готель \"Люкс\""}, []),
])
def test_change_from_the_chat_is_saved_right_or_explained(text, clean, wrong):
    assert saved(demo.review(text, ALL)) == (clean, wrong)


@pytest.mark.parametrize("field", ALL)
def test_the_advised_wording_of_a_change_is_understood(field):
    for lang in ("uk", "en"):
        advice = f"{demo.get_title(field)[lang]} {demo.EXAMPLES[field]}"
        assert advice in demo.review(f"{demo.get_title(field)[lang]}: не знаю", ALL)["message"][lang]
        assert list(saved(demo.review(advice, ALL))[0]) == [field], advice


def test_city_in_quotes_goes_to_the_empty_field():
    """Після «візьміть її в лапки» людина пише лише «Пекарі», а назва підприємства вже записана."""
    fields = GROUPS["basic_info"]["fields"]
    assert demo.collect("«Пекарі»", fields, ["enterprise", "date"])["fields"] == {"city": "«Пекарі»"}
    assert demo.collect("ПП «Зоря»", fields, ["enterprise", "date"])["fields"] == {"enterprise": "Зоря"}


def test_company_name_in_another_case_is_asked_in_quotes():
    reply = demo.review("зміни підприємство на Калину", ALL)
    assert reply["action"] == "chat" and "в лапках" in reply["message"]["uk"]


@pytest.mark.parametrize("text", [
    "Львів, Вигадана Ромашка, 15.01.2027",
    "15.01.2027, м. Львів, підприємство Вигадана Ромашка",
    "Місто Львів, ПП «Вигадана Ромашка», 15.01.2027",
    "Місто: Львів, підприємство: Вигадана Ромашка, дата: 15.01.2027",
    "місто - Львів, підприємство – Вигадана Ромашка, дата — 15.01.2027",
    "Дата укладення: 15.01.2027; назва підприємства замовника: Вигадана Ромашка; місто: Львів",
    "Приватне підприємство «Вигадана Ромашка», Львів, 15.01.2027",
    "підприємство Вигадана Ромашка місто Львів дата 15.01.2027",
    "Привіт! м. Львів та ПП Вигадана Ромашка, 15.01.2027",
])
def test_basic_info_in_any_wording(text):
    assert collect("basic_info", text) == {"city": "Львів", "enterprise": "Вигадана Ромашка", "date": "15.01.2027"}


@pytest.mark.parametrize("text, fields", [
    ("місто - Київ", {"city": "Київ"}),
    ("Підприємство: Калина", {"enterprise": "Калина"}),
    ("підприємство - Калина", {"enterprise": "Калина"}),
    ("Назва: Калина", {"enterprise": "Калина"}),
    ("Місто: , підприємство: ТОВ", {}),
    ("Калина - підприємство, Київ - місто", {}),
    ("м. Львів, Львівська обл., Калина", {"city": "Львів"}),
    ("ось дані: Київ, Калина", {}),
    ("не знаю", {}),
    ("Привіт!", {}),
])
def test_labelled_or_unclear_basic_info(text, fields):
    """Значення з підписом іде у своє поле без розділового знака, а незрозуміле краще перепитати."""
    assert collect("basic_info", text) == fields


def test_date_in_words():
    assert collect("basic_info", "15 січня 2027 року")["date"] == "15 січня 2027 року"


@pytest.mark.parametrize("text", ["99.99.2027", "115.01.2027", "15.01.20277", "115 січня 2027"])
def test_wrong_date_is_not_cut_to_a_plausible_one(text):
    """Значення йде далі як є, а чому воно хибне, пояснює validation.py."""
    assert demo.review(f"Зміни дату на {text}", ALL)["fields"] == {"date": text}


CUSTOMER, PERFORMER = "Іваненка Івана Івановича", "Петренко Петро Петрович"


@pytest.mark.parametrize("text", [
    f"{CUSTOMER}, {PERFORMER}",
    f"{CUSTOMER} та {PERFORMER}",
    f"Замовник: {CUSTOMER}, виконавець: {PERFORMER}",
    f"виконавець {PERFORMER}, замовник {CUSTOMER}",
    f"{PERFORMER} — виконавець, {CUSTOMER} — замовник",
    f"ПІБ замовника {CUSTOMER}\nПІБ виконавця {PERFORMER}",
    f"директор {CUSTOMER}, виконавець {PERFORMER}",
    f"Замовник: в особі директора {CUSTOMER}; виконавець: {PERFORMER}",
    f"в особі директора {CUSTOMER}, {PERFORMER}",
    f"В особі директора {CUSTOMER} та {PERFORMER}",
])
def test_parties_are_not_mixed_up(text):
    assert collect("names", text) == {"full_name_customer": CUSTOMER, "full_name_performer": PERFORMER}


def test_unclear_parties_are_asked_again():
    assert collect("company_ids", "замовник 00000001, 00000002") == {}
    assert collect("company_ids", "00000001, 00000002, 00000003") == {}
    assert collect("names", f"Іваненка, {PERFORMER}") == {}
    assert demo.collect("не знаю", GROUPS["company_ids"]["fields"], ())["action"] == "chat"


@pytest.mark.parametrize("group, first, second", [
    ("company_ids", "12345", "00000002"),
    ("phones", "09900000011", "0990000002"),
    ("phones", "099 000 00 1", "0990000002"),
    ("banking", "0" * 27, IBAN + "2"),
])
def test_wrong_value_of_one_party_does_not_pass_its_place_to_the_other(group, first, second):
    assert list(collect(group, f"{first}, {second}").values()) == [first, second]


def test_question_is_not_taken_for_an_answer():
    assert demo.collect("а як це писати?", GROUPS["names"]["fields"], ())["action"] == "chat"


@pytest.mark.parametrize("text", [
    "Зміни місто на Одеса", "Зміни місто з Київ на Одеса", "Зміни адресу на вул. Нова, 3, Одеса", "напишу пізніше", "Я хочу скласти договір",
    "я помилився", "давай далі", "далі", "не те місто, треба Одеса", "Київ, напишу пізніше", "місто напишу пізніше",
])
@pytest.mark.parametrize("group", GROUPS)
def test_phrase_is_not_saved_as_an_answer(group, text):
    reply = demo.collect(text, GROUPS[group]["fields"], ())
    assert reply["action"] == "chat" and "в самому договорі" in reply["message"]["uk"]


@pytest.mark.parametrize("group, text", [
    ("basic_info", "0990000003"),
    ("names", "20 січня 2027 року"),
    ("names", "Я Петренко Петро Петрович"),
    ("company_ids", "код 00000001, телефон 0990000003"),
    ("addresses", "м. Львів, вул. Вигадана"),
])
def test_value_that_does_not_look_like_the_field_is_asked_again(group, text):
    assert collect(group, text) == {}


def test_everything_in_one_message_fills_only_the_fields_that_are_asked():
    text = "Місто: Львів, підприємство: Калина, дата: 15.01.2027, телефон замовника: 0990000001, адреса замовника: 00001, м. Київ, вул. Нова, 1"
    assert collect("basic_info", text) == {"city": "Львів", "enterprise": "Калина", "date": "15.01.2027"}
    assert collect("basic_info", "місто Львів, телефон 0990000001") == {"city": "Львів"}


@pytest.mark.parametrize("group, text, values", [
    ("basic_info", "Дніпро, Телефонна Компанія, 15.01.2027", ["Дніпро", "Телефонна Компанія", "15.01.2027"]),
    ("basic_info", "Хотів, Зміна, 15.01.2027", ["Хотів", "Зміна", "15.01.2027"]),
    ("basic_info", "Львів, «Не просто кава», 15.01.2027", ["Львів", "Не просто кава", "15.01.2027"]),
    ("basic_info", "підприємство На розі, Львів, 15.01.2027", ["Львів", "На розі", "15.01.2027"]),
    ("names", "Осіпніков Я. П., Поставний Петро", ["Осіпніков Я. П.", "Поставний Петро"]),
    ("phones", "номер телефону підприємства 0990000001", ["0990000001"]),
    ("company_ids", "Номери: 00000001, 00000002", ["00000001", "00000002"]),
    ("banking", f"номер рахунку підприємства {IBAN}1", [f"{IBAN}1"]),
    ("addresses", "79000, місто Львів, вул. Договірна, будинок номер 5", ["79000, місто Львів, вул. Договірна, будинок номер 5"]),
    ("terms", "потрібно 5 днів на рахунок з дати акту, акт до 10 числа, 1 рік", ["10", "5", "1 року"]),
    ("terms", "10, розрахунок 5, 1 рік", ["10", "5", "1 року"]),
])
def test_ordinary_answer_with_a_similar_word_is_still_accepted(group, text, values):
    assert collect(group, text) == dict(zip(GROUPS[group]["fields"], values))


def test_one_answer_goes_to_the_field_that_is_still_empty():
    assert collect("phones", "0990000001") == {"customer_phone_number": "0990000001"}
    assert collect("phones", "0990000002", {"customer_phone_number"}) == {"performer_phone_number": "0990000002"}
    assert collect("basic_info", "Калина", {"city", "date"}) == {"enterprise": "Калина"}


def test_addresses_split_by_semicolon_or_postal_code():
    first, second = "00001, м. Львів, вул. Вигадана, 1", "00002, м. Львів, вул. Вигадана, 2"
    fields = GROUPS["addresses"]["fields"]
    for text in (f"{first}; {second}", f"{first} та {second}", f"Адреса замовника: {first}, адреса виконавця: {second}"):
        assert collect("addresses", text) == dict(zip(fields, (first, second)))
    first, second = "вул. Вигадана, 1, м. Львів, 00001", "вул. Вигадана, 2, м. Львів, 00002"
    for text in (f"{first}; {second}", f"{first}, {second}", f"Замовник: {first}; виконавець: {second}"):
        assert collect("addresses", text) == dict(zip(fields, (first, second)))


@pytest.mark.parametrize("text", ["вул. Вигадана, 1, м. Львів, 79000", "м. Львів, 79000, вул. Вигадана, 1", "79000, м. Львів, вул. Вигадана, 1"])
def test_one_address_is_not_divided_between_the_parties(text):
    assert collect("addresses", text) == {"customer_postal_address_and_zip_code": text}
    assert demo.review(f"Зміни адресу виконавця на {text}", ALL)["fields"] == {"performer_postal_address_and_zip_code": text}


@pytest.mark.parametrize("text", [
    "вул. Вигадана, 1, м. Львів; 79000",
    "замовник: 79000",
    "м. Львів, вул. Вигадана, 1, м. Київ, вул. Нова, 2",
    "м. Львів, 79000, вул. Вигадана, 1, м. Київ, 01001, вул. Нова, 2",
])
def test_unclear_addresses_are_asked_again(text):
    assert collect("addresses", text) == {}


@pytest.mark.parametrize("text, result", [
    ("до 10 числа, 5 днів, 1 рік", ("10", "5", "1 року")),
    ("10, 5, 6 місяців", ("10", "5", "6 місяців")),
    ("до 10 числа, 5 банківських днів, один рік", ("10", "5 банківських", "одного року")),
    ("на 2 роки, оплата 5 банківських днів, акт до 10 числа", ("10", "5 банківських", "2 років")),
    ("оплата: 5, акт: 10, строк: 1 рік", ("10", "5", "1 року")),
    ("5 днів на оплату, 10 акт, 1 рік і 6 місяців", ("10", "5", "1 року і 6 місяців")),
    ("до 10 числа 5 днів 1,5 року", ("10", "5", "1,5 року")),
    ("договір на 90 днів, оплата 5 днів, акт до 10", ("10", "5", "90 днів")),
    ("до 10 числа, 5 днів, до 31 грудня 2027 року", ("10", "5", None)),
    ("до 10 числа, 5 днів, до кінця 2027 року", ("10", "5", None)),
    ("10, 5-7 днів, 1 рік", ("10", None, "1 року")),
    ("до 10 числа, 2 тижні, 1 рік", ("10", "2 тижні", "1 року")),
])
def test_terms(text, result):
    """None: значення незрозуміле, його треба перепитати."""
    assert collect("terms", text) == {f: v for f, v in zip(GROUPS["terms"]["fields"], result) if v}


@pytest.mark.parametrize("text, fields", [
    ("до кінця 2027 року", {}),
    ("до 31 грудня 2027 року", {}),
    ("строк 1", {}),
    ("строк договору 90 днів", {"contract_validity_period": "90 днів"}),
])
def test_contract_period_is_not_taken_for_another_number(text, fields):
    assert collect("terms", text) == fields


@pytest.mark.parametrize("text, missing, fields", [
    ("7", "money_transfer_deadline", {"money_transfer_deadline": "7"}),
    ("12", "date_act_signed", {"date_act_signed": "12"}),
    ("90 днів", "contract_validity_period", {"contract_validity_period": "90 днів"}),
    ("до 31 грудня 2027 року", "contract_validity_period", {}),
    ("12", "contract_validity_period", {}),
])
def test_one_term_goes_to_the_field_that_is_still_empty(text, missing, fields):
    assert collect("terms", text, set(GROUPS["terms"]["fields"]) - {missing}) == fields


def test_long_answer_does_not_hang_the_server():
    start = time.perf_counter()
    for text in ("1" * 1000, "назва " * 200, "Назва" * 200 + "«", "ТОВ " * 250, "«а " * 300):
        demo.review(text, ALL)
        for group in GROUPS:
            collect(group, text)
    assert time.perf_counter() - start < 5  # до виправлення сама лише тисяча одиниць займала 14 секунд


@pytest.mark.parametrize("text", ["Генеруй", "ок", "Так, все вірно", "yes", "Download", "завантажити", "Завантаж файл", "Завантажити DOCX", "скачай", "дай файл"])
def test_review_confirms(text):
    assert demo.review(text, ALL)["action"] == "generate"


@pytest.mark.parametrize("text", ["ні", "не генеруй", "не завантажуй", "щось не так", "привіт", "Thank you", "дякую"])
def test_review_does_not_generate_without_consent(text):
    assert demo.review(text, ALL)["action"] == "chat"


@pytest.mark.parametrize("text, fields", [
    ("Зміни місто на Одеса", {"city": "Одеса"}),
    ("місто Одеса", {"city": "Одеса"}),
    ("дата 20.01.2027", {"date": "20.01.2027"}),
    ("Зміни дату на 20 січня 2027 року", {"date": "20 січня 2027 року"}),
    ("Телефон замовника 0990000003", {"customer_phone_number": "0990000003"}),
    ("Зміни ПІБ виконавця на Сидоренко Сидір", {"full_name_performer": "Сидоренко Сидір"}),
    ("ПІБ виконавця: Сидоренко Сидір", {"full_name_performer": "Сидоренко Сидір"}),
    (f"IBAN виконавця {IBAN}3", {"performer_iban": f"{IBAN}3"}),
    ("Зміни адресу замовника на 00003, м. Одеса, вул. Нова, 3", {"customer_postal_address_and_zip_code": "00003, м. Одеса, вул. Нова, 3"}),
    ("строк оплати 7 днів", {"money_transfer_deadline": "7"}),
    ("акт до 12 числа", {"date_act_signed": "12"}),
    ("строк договору на 2 роки", {"contract_validity_period": "2 років"}),
    ("назва підприємства Калина", {"enterprise": "Калина"}),
])
def test_review_changes_one_field(text, fields):
    reply = demo.review(text, ALL)
    assert (reply["action"], reply.get("fields")) == ("update", fields)


REVIEW_VALUES = {
    "city": ("Львів", "Одеса"), "enterprise": ("Калина", "Нова Ромашка"), "date": ("15.01.2027", "20 січня 2027 року"),
    "full_name_customer": ("Іваненка Івана", "Сидоренка Сидора"), "full_name_performer": ("Петренко Петро", "Сидоренко Сидір"),
    "customer_phone_number": ("0990000001", "+380 00 000 00 03"), "performer_phone_number": ("0990000002", "0990000004"),
    "customer_edrpou": ("00000001", "00000003"), "performer_edrpou": ("00000002", "00000004"),
    "customer_iban": (IBAN + "1", IBAN + "3"), "performer_iban": (IBAN + "2", IBAN + "4"),
    "customer_postal_address_and_zip_code": ("00001, м. Львів, вул. Перша, 1", "вул. Нова, 3, м. Одеса, 65000"),
    "performer_postal_address_and_zip_code": ("вул. Друга, 2, м. Львів, 00002", "00004, м. Одеса, вул. Дорога на Рясне, 4"),
    "date_act_signed": ("10", "12"), "money_transfer_deadline": ("5", "7"), "contract_validity_period": ("1 рік", "6 місяців"),
}


@pytest.mark.parametrize("field", ALL)
def test_every_field_can_be_changed_by_its_name_from_the_summary(field):
    name = demo.FIELD_METADATA[field]["description"]
    old, new = REVIEW_VALUES[field]
    for text in (f"Зміни {name} на {new}", f"{name}: {new}", f"{name} - {new}", f"Ні, {name} {new}", f"Так, але зміни {name} на {new}"):
        assert demo.review(text, ALL).get("fields") == {field: new}, text
    if " на " not in new:
        assert demo.review(f"Зміни {name} з {old} на {new}", ALL)["fields"] == {field: new}
    for text in (f"Зміни {name}", f"Зміни {name} на", f"Так, але зміни {name}", f"Добре, тільки {name}", f"Зміни {name} на не знаю"):
        assert demo.review(text, ALL)["action"] == "chat", text


@pytest.mark.parametrize("field", ALL)
def test_answer_about_another_field_is_not_saved_during_collection(field):
    """Те саме, що користувач може написати на етапі перевірки, на кроці з іншими полями лише перепитуємо."""
    name, value = demo.FIELD_METADATA[field]["description"], REVIEW_VALUES[field][1]
    for group in GROUPS.values():
        for text in (f"Зміни {name} на {value}", f"{name}: {value}", f"{name} {value}"):
            if field not in group["fields"]:
                assert demo.collect(text, group["fields"], ())["action"] == "chat", (group["id"], text)


@pytest.mark.parametrize("text, fields", [
    ("Зміни кількість днів на оплату з 5 на 7", {"money_transfer_deadline": "7"}),
    ("Зміни число днів на оплату на 7", {"money_transfer_deadline": "7"}),
    ("Зміни місто на Кодима", {"city": "Кодима"}),
    ("Зміни підприємство на Телефонна Компанія", {"enterprise": "Телефонна Компанія"}),
    ("Зміни підприємство на Телефон Плюс", {"enterprise": "Телефон Плюс"}),
    ("Назва підприємства: Погляд на світ", {"enterprise": "Погляд на світ"}),
    ("Ні. Прізвище та ім'я виконавця Сидоренко Сидір", {"full_name_performer": "Сидоренко Сидір"}),
])
def test_review_tells_the_name_of_a_field_from_its_value(text, fields):
    assert demo.review(text, ALL).get("fields") == fields


@pytest.mark.parametrize("text", [
    "Так, але зміни місто",
    "Зміни місто на Одеса і дату на 20.01.2027",
    "Зміни дату на 20.01.2027 і місто на Одеса",
    "Зміни адресу замовника з вул. Дорога на Рясне, 1 на вул. Нова, 2",
    "Зміни строк договору до 31 грудня 2027 року",
])
def test_review_asks_again_when_the_new_value_is_unclear(text):
    assert demo.review(text, ALL)["action"] == "chat"


def test_review_asks_whose_data_it_is():
    assert "замовника чи виконавця" in demo.review("Телефон 0990000003", ALL)["message"]["uk"]


def test_question_does_not_change_or_confirm_anything():
    for text in ("Можна змінити місто?", "Все вірно?"):
        assert demo.review(text, ALL)["action"] == "chat"


@pytest.mark.parametrize("text, city, name", [
    ("Львів і «Калина»", "Львів", "Калина"),
    ("Кривий Ріг та «Калина», 15.01.2027", "Кривий Ріг", "Калина"),
    ('Львів and "Kalyna"', "Львів", "Kalyna"),
    ("«Львів» і «Калина»", "Львів", "Калина"),
    ("Кривий Ріг - «Калина»", "Кривий Ріг", "Калина"),
    ("Кривий Ріг\n«Калина»\n15.01.2027", "Кривий Ріг", "Калина"),
    ("Торговий дім і «Ромашка», Львів", "Львів", "Торговий дім і «Ромашка»"),
    ("Львів, назва компанії Калина", "Львів", "Калина"),
    ("назва нашої фірми Калина, Львів", "Львів", "Калина"),
    ("підприємство Калина у місті Львів", "Львів", "Калина"),
    ("Львів, «Агро-АТ»", "Львів", "Агро-АТ"),
    ("Львів, АТ-Сервіс", "Львів", "АТ-Сервіс"),
    ("місто не Київ, а Львів, «Не кава, а чай»", "Львів", "Не кава, а чай"),
])
def test_city_and_company_name_keep_their_own_words(text, city, name):
    found = demo.collect(text, GROUPS["basic_info"]["fields"], [])["fields"]
    clean, errors = normalize_answers("nadannya_poslug", found)
    assert (clean.get("city"), clean.get("enterprise"), errors) == (city, name, [])


@pytest.mark.parametrize("text", ["Львів, «Калина» ООО", "ООО «Калина», Львів", "Калина - ТОВ, Львів"])
def test_other_company_form_is_refused_and_the_city_stays(text):
    clean, errors = normalize_answers("nadannya_poslug", demo.collect(text, GROUPS["basic_info"]["fields"], [])["fields"])
    assert clean == {"city": "Львів"} and [e["field"] for e in errors] == ["enterprise"]


@pytest.mark.parametrize("text, fields", [
    ("дата не 15.01.2027, а 20.01.2027", {"date": "20.01.2027"}),
    ("зміни дату не на 15.01.2027, а на 20.01.2027", {"date": "20.01.2027"}),
    ("оплата не 5 днів, а 7", {"money_transfer_deadline": "7"}),
    ("строк дії не 1 рік, а 6 місяців", {"contract_validity_period": "6 місяців"}),
    ("ПІБ виконавця не Петренко Петро, а Сидоренко Сидір", {"full_name_performer": "Сидоренко Сидір"}),
    ("назва не «Зоря», а «Калина»", {"enterprise": "Калина"}),
    ("the city is not Київ but Львів", {"city": "Львів"}),
])
def test_not_this_but_that_takes_the_second_value(text, fields):
    reply = demo.review(text, ALL)
    assert (reply["action"], reply.get("fields")) == ("update", fields)


@pytest.mark.parametrize("text", ["місто неправильне, треба Київ", "назва неправильна, треба Зоря", "назва насправді Зоря", "назва саме Зоря", "назва десь Зоря", "місто саме Нью-Йорк"])
def test_words_around_a_correction_do_not_get_into_the_contract(text):
    assert demo.review(text, ALL)["action"] == "chat"


# Власний шаблон: сторони звуться інакше, а одна назва (city) збігається з вбудованим шаблоном
OWN = ["landlord_full_name", "tenant_full_name", "tenant_iban", "sum", "total_sum", "city", "сума_на_руки"]


@pytest.mark.parametrize("text, field", [
    (" 5000 грн ", "sum"),
    ("Петренко Петро та Іваненко Іван", "customer_full_name"),
    ("DE00 0000", "customer_iban_eur"),
])
def test_field_of_an_own_template_takes_the_whole_answer(text, field):
    assert demo.extract(text, [field]) == {field: text.strip()}


@pytest.mark.parametrize("text, fields", [
    ("Зміни sum на 700", {"sum": "700"}),
    ("Зміни sum з 500 на 700", {"sum": "700"}),
    ("sum: 700", {"sum": "700"}),
    ("sum має бути 700", {"sum": "700"}),
    ("Зміни total_sum на -5", {"total_sum": "-5"}),
    ("Зміни Tenant Full Name на Петренко Петро", {"tenant_full_name": "Петренко Петро"}),
    ("landlord_full_name: ТОВ Дім на розі, sum", {"landlord_full_name": "ТОВ Дім на розі, sum"}),
    ("Зміни tenant iban на DE00", {"tenant_iban": "DE00"}),
    ("Зміни сума на руки на 700", {"сума_на_руки": "700"}),
    ("Зміни city на Одеса", {"city": "Одеса"}),
    ("Зміни місто на Одеса", {"city": "Одеса"}),
])
def test_review_changes_a_field_of_an_own_template_by_its_name(text, fields):
    reply = demo.review(text, OWN)
    assert (reply["action"], reply.get("fields")) == ("update", fields)


@pytest.mark.parametrize("text", ["Зміни ПІБ орендаря на Петренко Петро", "Зміни IBAN на DE00", "ПІБ: Так Ольга", "Зміни sum", "Зміни sum на", "Зміни sum на 700 і city на Одеса", "Зміни city з Ростов на Дону на Одеса", "привіт"])
def test_review_names_the_fields_of_an_own_template_when_unsure(text):
    reply = demo.review(text, OWN)
    assert reply["action"] == "chat" and "landlord full name, tenant full name, tenant iban, sum" in reply["message"]["uk"] and "Fields: landlord" in reply["message"]["en"]


def test_answer_of_the_same_step_can_be_corrected_at_once():
    reply = demo.collect("Зміни телефон замовника на 0990000003", GROUPS["phones"]["fields"], ["customer_phone_number"])
    assert reply["fields"] == {"customer_phone_number": "0990000003"}


def test_correction_is_not_taken_for_an_answer_about_an_own_field():
    filled = ["sum", "city", "tenant_iban"]
    for text, changed in (("Зміни sum на 700", {"sum": "700"}), ("зміни tenant iban на DE00", {"tenant_iban": "DE00"}), ("Зміни місто на Одеса", {"city": "Одеса"})):
        for field in ("total_sum", "customer_edrpou"):
            assert demo.collect(text, [field], filled)["fields"] == changed
    for text in ("Зміни умов заборонено", "sum: 700"):  # звичайний текст лишається відповіддю
        assert demo.collect(text, ["notes"], filled)["fields"] == {"notes": text}
    assert demo.collect("Телефон замовника 0990000003", ["customer_edrpou"], filled)["action"] == "chat"


def test_review_does_not_give_the_answer_to_the_wrong_party():
    fields = ["customer_iban", "performer_full_name"]
    assert demo.review(f"Зміни IBAN виконавця на {IBAN}3", fields)["action"] == "chat"
    assert demo.review(f"Зміни IBAN замовника на {IBAN}3", fields)["fields"] == {"customer_iban": f"{IBAN}3"}
