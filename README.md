<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/header.webp">
  <img src="assets/header-motion.webp" alt="Contract AI Builder: a stack of documents drawn with the project's own code" width="100%">
</picture>
</p>

Fills a contract for legal services through a chat. A language model reads the answers, the server checks them and puts them into a Word template. It is for people who would rather answer questions than edit a form. The interface and the contract are in Ukrainian.

Without an API key it runs in demo mode, where simple rules read the answers instead of the model.

<img src="assets/screens/dialogue.webp" alt="Chat in Ukrainian: the assistant asks for the city, the company and the date, then for the names of both sides, and saves each answer. A yellow bar says that this is demo mode" width="100%">

> [!IMPORTANT]
> This project has no connection to Diia, the Ukrainian government app and portal, despite the name of the repository. It does not give legal advice: show the document to a lawyer before you sign it.

<img src="assets/divider.webp" alt="" width="100%">

## What you can do with it

- Answer questions in groups, for example both phone numbers in one message. The app asks again for what is missing.
- See a mistake at once: a company code with 7 digits, an IBAN of the wrong length or a date like 31 June is not saved, and the chat says why.
- Check all 16 fields before the document is made and change any of them with a sentence like "Зміни дату на 20 січня 2027 року" (change the date to 20 January 2027).
- Download a DOCX. Only the placeholders change, and the text around them keeps its formatting.
- Add your own Word template: mark the fields with names in double curly braces, put the `.docx` in `backend/storage/templates` and restart the server. The chat asks one question per field. If you change the fields in the file later, restart the server again. To change an answer in demo mode, use the name of its field: "Зміни sum на 700" (change sum to 700).

<img src="assets/screens/review.webp" alt="The user asks to change the date to 20 January 2027, and the assistant shows the full list of fields with the new date" width="100%">

The finished document: the downloaded DOCX rendered in a browser. All names, codes and accounts are invented.

<img src="assets/screens/document.webp" alt="First page of the contract in Ukrainian: city, date, both sides, subject and payment terms, with the answers in place of the placeholders" width="100%">

## How it is built

```mermaid
flowchart LR
  A["Chat<br/>React"]:::warm --> B["Fields from text<br/>model or demo rules"]:::soft --> C["Checks<br/>Pydantic"]:::soft --> D["Answers<br/>SQLite"]:::soft --> E["Contract<br/>DOCX"]:::cool
  E ~~~ F[" "]:::gap ~~~ G[" "]:::gap
  classDef warm fill:#0C0F18,stroke:#FF4A1C,color:#F4F6FF
  classDef soft fill:#0C0F18,stroke:#FFB35C,color:#F4F6FF
  classDef cool fill:#0C0F18,stroke:#2F6BFF,color:#F4F6FF
  classDef gap fill:none,stroke:none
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

The answers stay in the SQLite file on the server. With a key they also go to the model provider you chose. In demo mode they are not sent anywhere.

## Run it

You need Python 3.12, and Node 22.12 or newer. Start the server:

```bash
git clone https://github.com/LatkoArtem/Diia_project
cd Diia_project
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
uvicorn main:app --app-dir backend --port 8000
```

Then the interface, in a second terminal in the same folder:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. In demo mode the button "Приклад" ("Example") types an invented answer for you.

If a port is taken, the command stops with an error. To use another one, copy `.env.example` to `.env` and set the port in two places, so that the interface and the server can find each other:

- Interface: `npm run dev -- --port 5174` and `CORS_ORIGINS=http://localhost:5174`.
- Server: `--port 8001` in the `uvicorn` command and `VITE_API_URL=http://127.0.0.1:8001`.

Then restart both.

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

- The language model mode was tested only against a local stub server, not with a live provider. All screenshots show demo mode.
- There is one template, a contract for legal services. Its text has flaws of its own: section numbers jump from 6 to 9, and clause 4.5 refers to clause 3.3, which does not exist.
- Demo mode understands short answers only. It asks again when it sees that an answer is about something else, but it knows only some common phrases and can still save a stray phrase or number as an answer. Read the list of all fields before you make the document: answers from earlier steps can be changed only there.
- Demo mode does not answer questions and does not change the grammatical case of a name. The contract period has to be a length, like "1 рік" (1 year), not an end date.
- The checks are simple. They look at the length of a code or an IBAN and at whether a date exists, not at checksums or registers. The fields of your own template are not checked at all.
- There are no accounts and no button to delete the answers. Run it on your own computer, not on a public server.
- It makes DOCX only, no PDF.

This [video](https://youtu.be/XLWUxPAxrvM) shows an early version, when the project was called Diia.Contract.
