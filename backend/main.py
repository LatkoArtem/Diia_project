import io
import logging
import os
from contextlib import asynccontextmanager

from docx import Document
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import Base, get_db
import database
import demo
import field_groups
import field_metadata
import llm
import models
import services
import templates_importer
import validation

logger = logging.getLogger("uvicorn")

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=database.engine)
    with database.SessionLocal() as db:
        templates_importer.run_auto_import(db)
    logger.info("Мовна модель підключена" if llm.is_configured() else "LLM_API_KEY не задано: працює демо-режим")
    yield

app = FastAPI(title="Contract AI Builder", lifespan=lifespan)

CORS_ORIGINS = os.getenv("CORS_ORIGINS") or "http://localhost:5173,http://127.0.0.1:5173"

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in CORS_ORIGINS.split(",")],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# === MODELS ===

class ChatMessage(BaseModel):
    role: str
    content: str

class ConversationalCollectRequest(BaseModel):
    session_id: str
    user_message: str = Field(max_length=4000)
    chat_history: list[ChatMessage] = []
    current_group_fields: list[str] = []

class ReviewIntentRequest(BaseModel):
    session_id: str
    user_message: str = Field(max_length=4000)
    chat_history: list[ChatMessage] = [] # Додали історію для контексту!

# === HELPERS ===

FAILED = {"uk": "Вибачте, сталася помилка. Спробуйте ще раз.", "en": "Sorry, something went wrong. Please try again."}

def load_session(session_id: str, db: Session = Depends(get_db)) -> models.ContractSession:
    session = db.get(models.ContractSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session

def get_available_templates(db: Session) -> list[models.ContractTemplate]:
    """Без шаблонів, чий файл прибрали або перейменували: документ із них уже не створити"""
    return [t for t in db.query(models.ContractTemplate).all() if services.template_path(t.code).exists()]

def get_template_fields(template: models.ContractTemplate) -> list[str]:
    return field_groups.get_all_required_fields(template.code, template.json_schema)

def describe(template: models.ContractTemplate) -> dict:
    """Усе, що потрібно сторінці: запитання, назви полів і текст документа"""
    return {
        "code": template.code,
        "name": templates_importer.TEMPLATE_NAMES.get(template.code) or {"uk": template.name, "en": template.name},
        "field_groups": [{**group, "example": [services.keep_together(a) for a in group["example"]]} if "example" in group else group
                         for group in field_groups.get_field_groups(template.code, template.json_schema)],
        "fields": {f: {"title": field_metadata.get_title(f), "hint": field_metadata.FIELD_METADATA.get(f, {}).get("hint")}
                   for f in get_template_fields(template)},
        "document": services.outline(Document(services.template_path(template.code))),
    }

def build_messages(system_prompt: str, history: list[ChatMessage], user_message: str) -> list[dict]:
    messages = [{"role": "system", "content": system_prompt}]
    for m in history:
        role = "assistant" if m.role in ["bot", "assistant"] else "user"
        messages.append({"role": role, "content": m.content})
    messages.append({"role": "user", "content": user_message})
    return messages

# === ENDPOINTS ===

@app.get("/config")
def get_config():
    """Інтерфейс показує, чи це демо, і чи йдуть дані до мовної моделі"""
    return {"demo": not llm.is_configured()}

@app.post("/assistant/review_mode")
def review_mode_chat(req: ReviewIntentRequest, db: Session = Depends(get_db)):
    """
    AI для фінального етапу. Визначає намір:
    1. 'generate' -> користувач погоджується.
    2. 'update' -> користувач хоче змінити поле.
    """
    # Отримуємо всі поля шаблону, щоб AI знав контекст
    all_fields = get_template_fields(load_session(req.session_id, db).template)
    if not llm.is_configured():
        return demo.review(req.user_message, all_fields)

    all_fields_desc = field_metadata.get_fields_context(all_fields)

    system_prompt = f"""
Ти — аналізатор фінального етапу заповнення договору.
Користувач перевіряє дані перед генерацією.

ТВОЯ ЗАДАЧА — Визначити намір користувача, враховуючи історію діалогу.

АЛГОРИТМ:
1. Якщо користувач погоджується ("Все ок", "Генеруй", "Так", "Правильно") -> поверни дію "generate".
2. Якщо користувач хоче щось виправити:
   - Якщо чітко вказано поле і нове значення -> "update".
   - Якщо користувач називає тільки значення (наприклад "+380..."), а в минулому повідомленні ти питав про це -> "update".
   - Якщо неясно -> "chat".

СПИСОК ПОЛІВ ШАБЛОНУ:
{all_fields_desc}

ФОРМАТ ВІДПОВІДІ (JSON):
Варіант 1 (Генерація):
{{"action": "generate", "message": "Створюю документ."}}

Варіант 2 (Зміна даних):
{{"action": "update", "fields": {{"key": "new_value"}}, "message": "Зрозумів, змінюємо [назва поля] на [значення]."}}

Варіант 3 (Просто балачки/Уточнення):
{{"action": "chat", "message": "Я не зрозумів. Уточніть, що саме змінити?"}}
"""
    try:
        # Останні повідомлення дають контекст
        return llm.ask_json(build_messages(system_prompt, req.chat_history[-6:], req.user_message), temperature=0.0)
    except Exception:
        logger.exception("Помилка мовної моделі на етапі перевірки")
        return {"action": "chat", "message": FAILED}

@app.post("/assistant/conversational_collect")
def conversational_collect(request: ConversationalCollectRequest, db: Session = Depends(get_db)):
    session = load_session(request.session_id, db)
    if not llm.is_configured():
        return demo.collect(request.user_message, request.current_group_fields, session.answers)

    fields_context = field_metadata.get_fields_context(request.current_group_fields)

    system_prompt = f"""
Ти — асистент, який допомагає заповнити договір. Твоя задача — зібрати поля:
{fields_context}

ПРАВИЛА:
1. Якщо користувач ставить питання — відповідай.
2. Якщо надає дані — витягни їх (JSON).
3. Якщо даних мало — подякуй і запитай решту.

ВАЖЛИВО (ОФТОП):
Якщо питання не про документи — поверни JSON:
{{"action": "chat", "message": "Вибачте, я можу відповідати лише на запитання, пов'язані з документами."}}
Далі запитай, чого бракує. Відповідай мовою користувача, але значення полів записуй українською.

ФОРМАТ:
{{"action": "chat", "message": "..."}}
АБО
{{"action": "extract", "fields": {{"field_name": "value"}}}}
""".strip()

    try:
        return llm.ask_json(build_messages(system_prompt, request.chat_history[-10:], request.user_message), temperature=0.1)
    except Exception:
        logger.exception("Помилка мовної моделі під час збору даних")
        return {"action": "chat", "message": FAILED}

@app.post("/session/{session_id}/answer")
def submit_answer(answer_data: dict, session: models.ContractSession = Depends(load_session), db: Session = Depends(get_db)):
    # Модель може повернути зайві поля: беремо лише ті, що є в шаблоні
    known = set(get_template_fields(session.template))
    answers = {k.lower(): v for k, v in answer_data.items() if k.lower() in known}
    clean_data, errors = validation.normalize_answers(session.template.code, answers)

    if clean_data:  # правильні значення не губимо через помилку в сусідньому
        session.answers = {**session.answers, **{field: services.keep_together(value) for field, value in clean_data.items()}}
        db.commit()

    return {"current_answers": session.answers, "updated_fields": list(clean_data), "errors": errors}

@app.post("/session/{session_id}/generate")
def generate_contract(session: models.ContractSession = Depends(load_session), db: Session = Depends(get_db)):
    output = io.BytesIO()
    try:
        services.generate_contract_docx(services.template_path(session.template.code), session.answers, output)
    except services.MissingFields as e:
        raise HTTPException(422, detail={"missing_fields": [field_metadata.get_title(f) for f in e.fields]})
    except Exception:
        logger.exception("Не вдалося згенерувати документ")
        raise HTTPException(500, "Не вдалося згенерувати документ.")

    session.status = models.SessionStatus.completed
    db.commit()

    return Response(
        content=output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": "attachment; filename=contract.docx"}
    )

@app.get("/templates")
def get_templates(db: Session = Depends(get_db)):
    return [describe(t) for t in get_available_templates(db)]

@app.post("/start_session")
def start_session(template_code: str, db: Session = Depends(get_db)):
    template = next((t for t in get_available_templates(db) if t.code == template_code), None)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    new_session = models.ContractSession(template_id=template.id)
    db.add(new_session)
    db.commit()

    return {"session_id": new_session.id, **describe(template)}
