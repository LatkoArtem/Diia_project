import pytest

import demo
import field_groups

GROUPS = {g["id"]: g for g in field_groups.FIELD_GROUPS["nadannya_poslug"]}
ALL = field_groups.get_all_required_fields("nadannya_poslug")
IBAN = "UA" + "0" * 26


def collect(group, text, filled=()):
    return demo.extract(text, GROUPS[group]["fields"], filled)


@pytest.mark.parametrize("group", GROUPS.values(), ids=GROUPS)
def test_the_example_of_every_group_fills_the_whole_group(group):
    assert set(demo.extract(group["example"], group["fields"])) == set(group["fields"])


@pytest.mark.parametrize("text", [
    "Львів, Вигадана Ромашка, 15.01.2027",
    "15.01.2027, м. Львів, підприємство Вигадана Ромашка",
    "Місто Львів, ПП «Вигадана Ромашка», 15.01.2027",
])
def test_basic_info_in_any_wording(text):
    assert collect("basic_info", text) == {"city": "Львів", "enterprise": "Вигадана Ромашка", "date": "15.01.2027"}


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
])
def test_parties_are_not_mixed_up(text):
    assert collect("names", text) == {"full_name_customer": CUSTOMER, "full_name_performer": PERFORMER}


def test_unclear_parties_are_asked_again():
    assert collect("company_ids", "замовник 00000001, 00000002") == {}
    assert collect("company_ids", "00000001, 00000002, 00000003") == {}
    assert demo.collect("не знаю", GROUPS["company_ids"]["fields"], ())["action"] == "chat"


def test_question_is_not_taken_for_an_answer():
    assert demo.collect("а як це писати?", GROUPS["names"]["fields"], ())["action"] == "chat"


def test_one_answer_goes_to_the_field_that_is_still_empty():
    assert collect("phones", "0990000001") == {"customer_phone_number": "0990000001"}
    assert collect("phones", "0990000002", {"customer_phone_number"}) == {"performer_phone_number": "0990000002"}
    assert collect("basic_info", "Калина", {"city", "date"}) == {"enterprise": "Калина"}


def test_addresses_split_by_semicolon_or_postal_code():
    first, second = "00001, м. Львів, вул. Вигадана, 1", "00002, м. Львів, вул. Вигадана, 2"
    fields = GROUPS["addresses"]["fields"]
    for text in (f"{first}; {second}", f"{first} та {second}", f"Адреса замовника: {first}, адреса виконавця: {second}"):
        assert collect("addresses", text) == dict(zip(fields, (first, second)))


@pytest.mark.parametrize("text, result", [
    ("до 10 числа, 5 днів, 1 рік", ("10", "5", "1 року")),
    ("10, 5, 6 місяців", ("10", "5", "6 місяців")),
    ("до 10 числа, 5 банківських днів, один рік", ("10", "5", "одного року")),
    ("на 2 роки, оплата 5 банківських днів, акт до 10 числа", ("10", "5", "2 років")),
])
def test_terms(text, result):
    assert collect("terms", text) == dict(zip(GROUPS["terms"]["fields"], result))


@pytest.mark.parametrize("text", ["Генеруй", "ок", "Так, все вірно"])
def test_review_confirms(text):
    assert demo.review(text, ALL)["action"] == "generate"


@pytest.mark.parametrize("text", ["ні", "не генеруй", "щось не так", "привіт"])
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


def test_review_asks_whose_data_it_is():
    assert "замовника чи виконавця" in demo.review("Телефон 0990000003", ALL)["message"]


def test_question_does_not_change_or_confirm_anything():
    for text in ("Можна змінити місто?", "Все вірно?"):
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


@pytest.mark.parametrize("text", ["Зміни ПІБ орендаря на Петренко Петро", "Зміни IBAN на DE00", "ПІБ: Так Ольга", "Зміни sum", "Зміни sum на", "привіт"])
def test_review_names_the_fields_of_an_own_template_when_unsure(text):
    reply = demo.review(text, OWN)
    assert reply["action"] == "chat" and "landlord full name, tenant full name, tenant iban, sum" in reply["message"]


def test_review_does_not_give_the_answer_to_the_wrong_party():
    fields = ["customer_iban", "performer_full_name"]
    assert demo.review(f"Зміни IBAN виконавця на {IBAN}3", fields)["action"] == "chat"
    assert demo.review(f"Зміни IBAN замовника на {IBAN}3", fields)["fields"] == {"customer_iban": f"{IBAN}3"}
