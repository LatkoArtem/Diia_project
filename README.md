<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/header.webp">
  <img src="assets/header-motion.webp" alt="Contract AI Builder: a stack of documents drawn with the project's own code" width="100%">
</picture>
</p>

Fills a contract for legal services through a chat. You answer in short phrases, the server checks the format of every value, and the contract next to the chat fills itself in. At the end you download a Word file. It is for people who would rather answer questions than edit a form. The interface is in English and Ukrainian. The contract is in Ukrainian, so names, cities and addresses have to be too.

**[Open the live demo](https://latkoartem.github.io/Diia_project/)**: press Start, then "Fill everything".

<img src="assets/screens/dialogue.webp" alt="On the left a chat in English on cream paper asks for phone numbers, on the right the Ukrainian contract as a white sheet with 5 of 16 fields filled in and the two phone fields highlighted" width="100%">

With an API key a language model reads the answers. Without one simple rules do it, and the live demo works this way: it has no language model.

> [!IMPORTANT]
> This project has no connection to Diia, the Ukrainian government app and portal, despite the name of the repository. It does not give legal advice: show the document to a lawyer before you sign it.

<img src="assets/divider.webp" alt="" width="100%">

## What you can do with it

- Answer seven questions, for example both phone numbers in one message. A list at the start shows what you will need. The answer lights up for a moment in the contract, then the sheet scrolls to the fields of the next question.
- See a mistake at once: a phone number without one digit, a city typed as "Hello", a date like 31 June or a director's name in the wrong grammatical case is not saved, and the reason appears in the chat and next to the empty field. The right values from the same message are kept, and so is a value that was already there.
- Click any field in the contract to change it, or write a sentence like "Change the date to January 20, 2027". Ukrainian works too, and the date is written in Ukrainian either way. The chat shows what the value was and what it is now.
- Download a DOCX that looks like an official document: A4 margins, justified text, clause numbers on a hanging indent, both sides next to each other at the end, real page numbers. Only the placeholders change, and the text around them keeps its formatting.
- Add your own Word template: mark the fields with names in double curly braces, put the `.docx` in `backend/storage/templates` and restart the server. The chat asks one question per field. If you change the fields in the file later, restart the server again. To change an answer in the chat in demo mode, use the name of its field: "Change sum to 700".

<img src="assets/screens/edit.webp" alt="All 16 fields are filled in. The date field is open for editing in the contract and shows an error: there is no such date as 31.06.2027 in the calendar" width="100%">

When the file is downloaded, "New contract" starts again from an empty sheet. If it is not downloaded yet, the page asks first.

On a phone the chat and the contract are two tabs. A field opens at the bottom of the screen, and a button leads to the next empty one. The page follows the light or dark theme of the system.

<img src="assets/screens/phone.webp" alt="Three phone screens: the chat, the contract with a field to fill in, and the form for changing the date" width="100%">

The finished document: a downloaded DOCX drawn in a browser, so Word may place lines a little differently. All names, codes and accounts are invented.

<img src="assets/screens/document.webp" alt="Top of the contract in Ukrainian: city, date, both sides and the subject of the contract as numbered clauses, with the answers in place of the placeholders" width="100%">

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
| Interface | React, Vite, plain CSS with all colours and sizes as variables | `frontend/src` |
| Server | FastAPI | `backend/main.py` |
| Language model | any provider with an OpenAI-compatible API | `backend/llm.py` |
| Demo rules | regular expressions | `backend/demo.py` |
| Checks and formatting of values | Pydantic | `backend/validation.py` |
| Document | python-docx | `backend/services.py` |
| Data | SQLite, SQLAlchemy | `backend/models.py` |

The answers stay in the SQLite file on the server. With a key they also go to the model provider you chose. In demo mode they are not sent anywhere.

The live demo has no server at all. The page loads Python built for the browser ([Pyodide](https://pyodide.org)) and runs the same FastAPI application there, with the same rules, checks and Word template. The code for this is in `frontend/src/browser`. The first start takes up to 20 seconds.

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

Open http://localhost:5173. In demo mode the button "Answer with an example" gives an invented answer for you.

To build the page of the live demo, run `npm run build:pages` in `frontend` with the virtual environment active. GitHub Actions does the same after every change in `main`.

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

The tests fill the real template and check that every field is in place and that the formatting around it did not change. They also cover the validation, the demo rules and the whole dialogue over HTTP, from the greeting to the DOCX. `npm test` in `frontend` checks the order of the questions, the examples and the texts in both languages. GitHub Actions runs all of this together with the linter and the build of the interface.

What was checked and how:

- Demo mode: the whole dialogue in Chrome, from the first question to the downloaded file, on screens 1440, 1024, 768, 390 and 360 pixels wide, in both languages and both themes, and in the tests.
- The on-screen keyboard of a phone: only imitated in Chrome, not tried on a real device.
- The DOCX: rendered in a browser, not opened in Microsoft Word.
- Requests to a model: only against a local stub server in the tests. No live provider was called for this version.

## What it does not do yet

- The language model mode was tested only against a local stub server, not with a live provider. All screenshots show demo mode.
- There is one template, a contract for legal services, and no lawyer has checked its text. The customer in it is a private enterprise (приватне підприємство), so the name of a company of another kind, like ТОВ or ФОП, is refused with an explanation, wherever in the name the kind stands.
- The page shows the text of the contract and the place of every field, not the exact Word layout: the page uses Source Serif 4, the file uses Times New Roman, and page breaks and footers are only in the file.
- Demo mode understands short answers in Ukrainian and simple ones in English. It refuses greetings, commands and lone words that do not look like a name, but it knows only some phrases, so a stray capitalised word can still become an answer. Put a comma, "і" or a new line between the city and the company name: without other words the first one is taken as the city. The chat repeats what it saved. Read the contract before you download it.
- Demo mode does not answer questions. It turns "на Одесу" into the city Одеса and refuses other cases, like "Одесі" or "Києва". It knows them by their endings, so a case that looks like a real name, for example "Макіївці" next to Чернівці, is saved as it is. If it refuses a right name, put the name in quotation marks.
- The check of a person's name looks only at common endings and first names. It notices "Іваненко Іван Іванович" or "Ковальська Анна" where the contract needs "Іваненка Івана Івановича" or "Ковальської Анни", and asks for the full name instead of "Петренко П.П.". A rare name can pass or be refused, and with initials "Іванова О.П." passes, because it can be either case.
- The contract period has to be a length, like "1 рік" (1 year), not an end date.
- The checks are simple. They look at the length of a code or an IBAN, at whether a date exists and at whether a name is in Ukrainian letters, not at checksums or registers. The fields of your own template are not checked at all.
- A reload of the page starts a new contract. The browser asks before that if the file is not downloaded yet.
- There are no accounts and no button to delete the answers. Run it on your own computer, not on a public server.
- It makes DOCX only, no PDF.
