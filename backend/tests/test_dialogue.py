"""Повний діалог через HTTP: ті самі запити, що їх надсилає інтерфейс."""
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from docx import Document

import database
import models
import services
import templates_importer


def say(client, session, text, group=None):
    body = {"session_id": session["session_id"], "user_message": text}
    if group is None:
        return client.post("/assistant/review_mode", json=body).json()
    return client.post("/assistant/conversational_collect", json={**body, "current_group_fields": group["fields"]}).json()


def save(client, session, fields):
    return client.post(f"/session/{session['session_id']}/answer", json=fields)


def fill_everything(client, session):
    for group in session["field_groups"]:
        reply = say(client, session, ("; " if group["id"] == "addresses" else ", ").join(group["example"]), group)
        assert reply["action"] == "extract", group["id"]
        assert set(save(client, session, reply["fields"]).json()["updated_fields"]) == set(group["fields"])


def document_text(response):
    assert response.status_code == 200, response.text
    return "\n".join(p.text for p in services.iter_paragraphs(Document(io.BytesIO(response.content)))).replace("\u00a0", " ")


def test_demo_dialogue_from_greeting_to_docx(client, session):
    assert client.get("/config").json() == {"demo": True}
    assert [t["code"] for t in client.get("/templates").json()] == ["nadannya_poslug"]
    assert session["name"] == {"uk": "Договір про надання юридичних послуг", "en": "Contract for legal services"}

    fill_everything(client, session)
    url = f"/session/{session['session_id']}"
    reply = say(client, session, "Зміни дату на 20 січня 2027 року")
    assert reply["action"] == "update"
    assert save(client, session, reply["fields"]).status_code == 200
    assert say(client, session, "Генеруй")["action"] == "generate"

    text = document_text(client.post(f"{url}/generate"))
    assert "м. Львів" in text and "20 січня 2027 року" in text and "15.01.2027" not in text
    assert "Приватне підприємство «Вигадана Ромашка» в особі директора Іваненка Івана Івановича" in text
    assert "Виконавець Петренко Петро Петрович" in text
    assert "до 10 числа місяця" in text and "протягом 5 днів з моменту" in text and "протягом 1 року." in text
    assert "{{" not in text


def test_short_values_do_not_break_across_lines_in_the_contract(client, session):
    save(client, session, {"customer_postal_address_and_zip_code": "00001, м. Львів, вул. Вигадана, 1", "contract_validity_period": "1 рік", "customer_iban": "UA" + "0" * 27})
    answers = save(client, session, {"date": "15 січня 2027 року"}).json()["current_answers"]
    assert answers["customer_postal_address_and_zip_code"] == "00001, м.\u00a0Львів, вул.\u00a0Вигадана,\u00a01"
    assert (answers["contract_validity_period"], answers["date"]) == ("1\u00a0року", "15\u00a0січня 2027\u00a0року")
    assert answers["customer_iban"] == "UA" + "0" * 27
    assert session["field_groups"][2]["example"][0] == "+380\u00a000\u00a0000\u00a000\u00a001"


def test_partial_answer_is_completed_by_the_next_message(client, session):
    group = session["field_groups"][2]
    first = say(client, session, "0990000001", group)
    assert save(client, session, first["fields"]).json()["current_answers"] == {"customer_phone_number": "+380990000001"}
    second = say(client, session, "0990000002", group)
    assert second["fields"] == {"performer_phone_number": "0990000002"}


def test_wrong_value_is_explained_and_only_the_right_one_is_saved(client, session):
    reply = save(client, session, {"customer_edrpou": "123", "performer_edrpou": "00000002"}).json()
    assert reply["current_answers"] == {"performer_edrpou": "00000002"}
    assert [(e["field"], e["value"]) for e in reply["errors"]] == [("customer_edrpou", "123")]
    assert reply["errors"][0]["message"]["en"] == "The code must have 8 digits (company) or 10 (person). You entered 3."


def test_unknown_fields_are_ignored(client, session):
    assert save(client, session, {"is_admin": "1"}).json() == {"current_answers": {}, "updated_fields": [], "errors": []}


def test_unfinished_contract_is_not_generated(client, session):
    save(client, session, {"city": "Львів"})
    reply = client.post(f"/session/{session['session_id']}/generate")
    assert reply.status_code == 422 and {"uk": "IBAN виконавця", "en": "Contractor's IBAN"} in reply.json()["detail"]["missing_fields"]


def test_error_does_not_reveal_server_details(client, session, monkeypatch):
    fill_everything(client, session)
    monkeypatch.setattr(services, "TEMPLATES_DIR", services.TEMPLATES_DIR / "nowhere")
    reply = client.post(f"/session/{session['session_id']}/generate")
    assert reply.status_code == 500 and reply.json() == {"detail": "Не вдалося згенерувати документ."}


def test_unknown_session_and_template(client):
    assert client.post("/session/none/answer", json={}).status_code == 404
    assert client.post("/start_session", params={"template_code": "none"}).status_code == 404


def test_only_listed_origins_get_cors_headers(client):
    allowed = client.get("/config", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-credentials" not in allowed.headers
    assert "access-control-allow-origin" not in client.get("/config", headers={"Origin": "https://example.com"}).headers


def test_own_template_from_questions_to_docx(client, tmp_path, monkeypatch):
    doc = Document()
    doc.add_paragraph("Я, {{DIRECTOR_NAME}}, отримав {{sum}} грн.")
    doc.save(tmp_path / "receipt.docx")
    monkeypatch.setattr(services, "TEMPLATES_DIR", tmp_path)
    with database.SessionLocal() as db:
        templates_importer.run_auto_import(db)
        try:
            session = client.post("/start_session", params={"template_code": "receipt"}).json()
            assert [g["fields"] for g in session["field_groups"]] == [["director_name"], ["sum"]]
            assert [g["title"]["en"] for g in session["field_groups"]] == ["director name", "sum"]
            for group, answer in zip(session["field_groups"], ("Петренко Петро", "5 000")):
                save(client, session, say(client, session, answer, group)["fields"])
            assert "director name, sum" in say(client, session, "Зміни ПІБ на Іваненко Іван")["message"]["uk"]
            save(client, session, say(client, session, "Зміни sum на 700")["fields"])
            assert say(client, session, "Генеруй")["action"] == "generate"
            text = document_text(client.post(f"/session/{session['session_id']}/generate"))
            assert text == "Я, Петренко Петро, отримав 700 грн."
        finally:
            db.query(models.ContractTemplate).filter_by(code="receipt").delete()
            db.commit()


def write_template(path, *texts):
    doc = Document()
    for text in texts:
        doc.add_paragraph(text)
    doc.save(path)


def test_templates_follow_the_files_after_a_restart(client, tmp_path, monkeypatch):
    path = tmp_path / "Оренда & ремонт.docx"
    monkeypatch.setattr(services, "TEMPLATES_DIR", tmp_path)
    (tmp_path / "broken.docx").write_text("це не документ Word")  # зіпсований файл не заважає решті

    def start():
        return client.post("/start_session", params={"template_code": path.stem})

    def fields(session):
        return [f for g in session["field_groups"] for f in g["fields"]]

    with database.SessionLocal() as db:
        try:
            write_template(path, "{{full_name}} {{sum}}")
            templates_importer.run_auto_import(db)
            opened_before = start().json()
            assert fields(opened_before) == ["full_name", "sum"]
            save(client, opened_before, {"full_name": "Петренко Петро", "sum": "700"})
            saved = db.query(models.ContractTemplate).filter_by(code=path.stem).one()
            saved.json_schema = {**saved.json_schema, "sum": {"question": "Вкажіть суму"}}  # запитання від моделі
            db.commit()

            write_template(path, "{{place}}: {{sum}}")
            templates_importer.run_auto_import(db)
            session = start().json()
            assert [g["prompt"]["uk"] for g in session["field_groups"]] == ["Введіть place.", "Вкажіть суму."]

            # Розмову, відкриту до зміни файлу, можна закінчити: сервер називає поле і приймає його
            url = f"/session/{opened_before['session_id']}/generate"
            assert client.post(url).json() == {"detail": {"missing_fields": [{"uk": "place", "en": "place"}]}}
            assert save(client, opened_before, say(client, opened_before, "place: Львів")["fields"]).status_code == 200
            assert document_text(client.post(url)) == "Львів: 700"

            write_template(path, "{{sum}}, {{place}}")
            templates_importer.run_auto_import(db)
            assert fields(start().json()) == ["sum", "place"]

            path.unlink()
            assert client.get("/templates").json() == [] and start().status_code == 404
        finally:
            db.query(models.ContractTemplate).filter_by(code=path.stem).delete()
            db.commit()


def test_new_field_of_the_built_in_template_is_asked_too(client, tmp_path, monkeypatch):
    built_in = services.TEMPLATES_DIR / "nadannya_poslug.docx"
    doc = Document(built_in)
    doc.add_paragraph("{{website}}")
    doc.save(tmp_path / built_in.name)
    with database.SessionLocal() as db:
        with monkeypatch.context() as m:
            m.setattr(services, "TEMPLATES_DIR", tmp_path)
            templates_importer.run_auto_import(db)
            groups = client.post("/start_session", params={"template_code": built_in.stem}).json()["field_groups"]
            assert len(groups) == 8 and groups[-1]["fields"] == ["website"]
        templates_importer.run_auto_import(db)
    assert len(client.post("/start_session", params={"template_code": built_in.stem}).json()["field_groups"]) == 7


@pytest.fixture
def fake_llm(monkeypatch):
    """Заглушка OpenAI-сумісного постачальника на локальному порту."""
    calls, replies = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append((self.path, self.headers["Authorization"], body))
            status, content = replies.pop(0)
            data = {"error": {"message": content}} if status != 200 else {
                "id": "1", "object": "chat.completion", "created": 0, "model": body["model"],
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
            }
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    yield calls, replies
    server.shutdown()


def test_model_is_called_through_the_configured_provider(client, session, fake_llm):
    calls, replies = fake_llm
    group = session["field_groups"][0]
    replies.append((200, '{"action": "extract", "fields": {"city": "Київ"}}'))
    assert client.get("/config").json() == {"demo": False}
    assert say(client, session, "Це буде Київ", group) == {"action": "extract", "fields": {"city": "Київ"}}

    path, auth, body = calls[0]
    assert (path, auth, body["model"]) == ("/v1/chat/completions", "Bearer test-key", "test-model")
    assert body["messages"][-1] == {"role": "user", "content": "Це буде Київ"}
    assert "city" in body["messages"][0]["content"]


def test_model_that_rejects_temperature_is_asked_again_without_it(client, session, fake_llm):
    calls, replies = fake_llm
    replies += [(400, "temperature is not supported"), (200, '{"action": "generate", "message": "ok"}')]
    assert say(client, session, "ок")["action"] == "generate"
    assert ["temperature" in body for _, _, body in calls] == [True, False]


@pytest.mark.parametrize("reply", [(401, "bad key"), (200, "це не JSON"), (200, "[1, 2]")])
def test_model_failure_becomes_a_message_for_the_user(client, session, fake_llm, reply):
    fake_llm[1].append(reply)
    answer = say(client, session, "Київ", session["field_groups"][0])
    assert answer["action"] == "chat" and "сталася помилка" in answer["message"]["uk"]
