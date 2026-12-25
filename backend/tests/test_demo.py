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


def test_field_of_an_own_template_takes_the_whole_answer():
    assert demo.extract(" 5000 грн ", ["sum"]) == {"sum": "5000 грн"}
