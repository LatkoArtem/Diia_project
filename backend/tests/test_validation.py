import pytest

from validation import normalize_answers


@pytest.mark.parametrize("field, raw, saved", [
    ("full_name_performer", "  петренко   ПЕТРО петрович ", "Петренко Петро Петрович"),
    ("full_name_customer", "дем'яненка в'ячеслава", "Дем'яненка В'ячеслава"),
    ("full_name_performer", "нечуй-левицький іван", "Нечуй-Левицький Іван"),
    ("city", "львів", "Львів"),
    ("city", "«Львів»", "Львів"),
    ("enterprise", "«Вигадана Ромашка»", "Вигадана Ромашка"),
    ("customer_phone_number", "099 123-45-67", "+380991234567"),
    ("customer_phone_number", 380991234567, "+380991234567"),
    ("performer_iban", "ua00 0000 0000 0000 0000 0000 0000 2", "UA" + "0" * 26 + "2"),
    ("customer_edrpou", 12345678, "12345678"),
    ("date_act_signed", "до 5 числа", 5),
    ("money_transfer_deadline", "10 днів", 10),
    ("contract_validity_period", "1\n року\x00", "1 року"),
    ("date", "29.02.2028", "29.02.2028"),
    ("date", "1/9/2027", "1/9/2027"),
    ("date", "20 січня 2027 року", "20 січня 2027 року"),
    ("date", "«5» Листопада 2027 р.", "«5» Листопада 2027 р."),
    ("date", "2027-01-15", "15.01.2027"),
    ("date", "January 20, 2027", "20 січня 2027 року"),
    ("date", "20 may 2027", "20 травня 2027 року"),
    ("contract_validity_period", "1 рік", "1 року"),
    ("contract_validity_period", "одного року", "одного року"),
    ("contract_validity_period", "півроку", "півроку"),
    ("enterprise", "Good Company", "Good Company"),
    ("customer_postal_address_and_zip_code", "79000, м. Львів, вул. Вигадана, 1", "79000, м. Львів, вул. Вигадана, 1"),
])
def test_value_is_normalized(field, raw, saved):
    assert normalize_answers("nadannya_poslug", {field: raw}) == ({field: saved}, [])


@pytest.mark.parametrize("field, raw, message", [
    ("full_name_customer", "Іван", "мінімум 2 слова"),
    ("customer_edrpou", "1234567", "Ви ввели: 7"),
    ("customer_edrpou", "1234567a", "тільки цифри"),
    ("customer_iban", "PL123", "починатися з UA"),
    ("customer_iban", "UA123", "Ви ввели: 5"),
    ("customer_phone_number", "12345", "занадто короткий"),
    ("customer_phone_number", "09900000011", "Ви ввели: 11"),
    ("customer_phone_number", "+380 99 123 45 6", "Ви ввели: 11"),
    ("date_act_signed", "45", "від 1 до 31"),
    ("money_transfer_deadline", "колись", "Вкажіть число"),
    ("money_transfer_deadline", "12345", "не більше ніж 365"),
    ("enterprise", "«»", "назву підприємства"),
    ("date", "99.99.2027", "немає в календарі"),
    ("date", "29.02.2027", "немає в календарі"),
    ("date", "31 червня 2027 року", "немає в календарі"),
    ("date", "15 бананів 2027", "немає в календарі"),
    ("date", "15.01.27", "наприклад 15.01.2027"),
    ("date", "колись", "наприклад 15.01.2027"),
    ("date", "June 31, 2027", "немає в календарі"),
    ("city", "Hello", "українськими літерами"),
    ("city", "12345", "українськими літерами"),
    ("full_name_performer", "12345 !!!", "українськими літерами"),
    ("full_name_customer", "Change the city to Kyiv", "українськими літерами"),
    ("full_name_customer", "це не ім'я, а довге речення про щось інше", "лише ім'я"),
    ("enterprise", "12345 !!!", "назву підприємства"),
    ("customer_phone_number", "1" * 20, "занадто довгий"),
    ("customer_postal_address_and_zip_code", "вул. Вигадана, 1", "індекс"),
    ("customer_postal_address_and_zip_code", "Hello 79000", "українською"),
    ("contract_validity_period", "до 31 грудня 2027 року", "а не дату"),
    ("contract_validity_period", "Hello", "а не дату"),
])
def test_wrong_value_is_rejected(field, raw, message):
    clean, errors = normalize_answers("nadannya_poslug", {field: raw, "money_transfer_deadline" if field == "city" else "city": "5" if field == "city" else "Львів"})
    assert clean == ({"money_transfer_deadline": 5} if field == "city" else {"city": "Львів"})
    assert [e["field"] for e in errors] == [field] and message in errors[0]["message"]["uk"] and errors[0]["message"]["en"]


def test_empty_values_are_skipped_and_unknown_templates_only_cleaned():
    assert normalize_answers("nadannya_poslug", {"city": " ", "date": None}) == ({}, [])
    assert normalize_answers("own", {"sum": " 5  000 "}) == ({"sum": "5 000"}, [])
