<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/header.webp">
  <img src="assets/header-motion.webp" alt="Contract AI Builder: a stack of documents drawn with the project's own code" width="100%">
</picture>
</p>

Builds a contract through a chat and fills a Word template. It is for people who need a standard contract and would rather answer questions than edit a form. The interface and the contract are in Ukrainian.

It runs without a key in a demo mode, where simple rules read the answers instead of a language model.

<img src="assets/screens/dialogue.webp" alt="Chat in Ukrainian: the assistant asks for the city, the company and the date, then for the names of both sides, and saves each answer. A yellow bar says that this is the demo mode" width="100%">

> [!IMPORTANT]
> This is a personal project. It has no connection to Diia, the Ukrainian government app and portal, despite the name of the repository. It does not give legal advice: show the document to a lawyer before you sign it.

<img src="assets/divider.webp" alt="" width="100%">

## What you can do with it

- Answer questions in groups, for example both phone numbers in one message. The app asks again for what is missing.
- See a mistake at once: a company code with 7 digits or an IBAN of the wrong length is not saved, and the chat says why.
- Check all 16 fields before the document is made and change any of them with a sentence like "Зміни місто на Одеса" (change the city to Odesa).
- Download a DOCX. Only the placeholders change, and the text around them keeps its formatting.
- Add your own Word template: mark the fields with names in double curly braces, put the `.docx` in `backend/storage/templates` and restart the server. The chat asks one question per field.

<img src="assets/screens/review.webp" alt="The user asks to change the city to Odesa, and the assistant shows the full list of fields with the new city" width="100%">

The finished document, drawn in a browser from the downloaded DOCX. All names, codes and accounts are invented.

<img src="assets/screens/document.webp" alt="First page of the contract in Ukrainian: city, date, both sides, subject and payment terms, with the answers in place of the placeholders" width="100%">

## How it is built

```mermaid
flowchart LR
  A["Chat<br/>React"]:::warm --> B["Fields from text<br/>model or demo rules"]:::soft --> C["Checks<br/>Pydantic"]:::soft --> D["Answers<br/>SQLite"]:::soft --> E["Contract<br/>DOCX"]:::cool
  classDef warm fill:#0C0F18,stroke:#FF4A1C,color:#F4F6FF
  classDef soft fill:#0C0F18,stroke:#FFB35C,color:#F4F6FF
  classDef cool fill:#0C0F18,stroke:#2F6BFF,color:#F4F6FF
```

| Part | Built with | Where |
|---|---|---|
| Interface | React, Vite | `frontend/src/App.jsx` |
| Server | FastAPI | `backend/main.py` |
| Language model | any provider with an OpenAI-compatible API | `backend/llm.py` |
| Demo rules | regular expressions | `backend/demo.py` |
| Checks and formatting of values | Pydantic | `backend/validation.py` |
| Document | python-docx | `backend/services.py` |
| Data | SQLite, SQLAlchemy | `backend/models.py` |

The answers stay in the SQLite file on the server. With a key they also go to the model provider you chose. In the demo mode they are not sent anywhere.

## Run it

You need Python 3.12 and Node 20.19 or newer. Start the server:

```bash
git clone https://github.com/LatkoArtem/Diia_project
cd Diia_project
python -m venv .venv
source .venv/bin/activate  # Windows: source .venv/Scripts/activate in Git Bash, .venv\Scripts\activate in cmd
pip install -r backend/requirements.txt
uvicorn main:app --app-dir backend --port 8000
```

Then the interface, in a second terminal in the same folder:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. In the demo mode the button "Приклад" ("Example") types an invented answer for you.

To use a model, copy `.env.example` to `.env`, set `LLM_API_KEY` and restart the server. `LLM_BASE_URL` and `LLM_MODEL` choose another provider and model. The same file explains the other variables: `DATABASE_FILE`, `CORS_ORIGINS` and `VITE_API_URL`.

## Tests

From the root of the project, with the same virtual environment:

```bash
pip install -r backend/requirements-dev.txt
python -m pytest
```

The tests fill the real template and check that every field is in place and that the formatting around it did not change. They also cover the validation, the demo rules and the whole dialogue over HTTP, from the greeting to the DOCX. GitHub Actions runs them together with the linter and the build of the interface.

What was checked and how:

- Demo mode: the whole dialogue in a browser, on a desktop and a phone screen, and in the tests.
- Requests to a model: only against a local stub server in the tests. No live provider was called for this version.

## What it does not do yet

- There is one template in the box, a contract for legal services. Its text has flaws of its own: section numbers jump from 6 to 9, and clause 4.5 refers to clause 3.3, which does not exist.
- The demo mode understands short answers only. It does not answer questions and does not change the grammatical case of a name.
- There are no accounts and no button to delete the answers. Run it on your own computer, not on a public server.
- It makes DOCX only, no PDF.

An [early version on video](https://youtu.be/XLWUxPAxrvM), in Ukrainian, with the old name and design.
