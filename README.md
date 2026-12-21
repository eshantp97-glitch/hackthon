# EduAssist AI 2.0 — Hackathon Edition

An inclusive student-assistance web app built with FastAPI, SQLite, a grounded document-retrieval layer, and Google's Gemini API. The interface is served by the same backend, so one Render Web Service hosts the website and REST API.

## What's upgraded

- **Gemini-powered student assistant:** uses the official `google-genai` Python SDK; set `GEMINI_API_KEY` on the server. Model is configurable with `GEMINI_MODEL` (default `gemini-2.5-flash`).
- **Grounded document Q&A:** PDF/TXT/MD uploads are extracted, chunked at query time, ranked against a student's question, and passed to Gemini with instructions to cite source titles and not invent institutional rules.
- **No-key fallback:** answers from matching document excerpts still work when Gemini is not configured or unavailable.
- **Opportunity matching:** state and study-level shortlist against a small curated directory of official Indian scholarship portals. It deliberately reports potential matches, not guaranteed eligibility.
- **Multilingual help:** chat replies and checklists support English, Hindi and Marathi via Gemini.
- **Administrative checklists:** tailored steps for exam forms, scholarships, admissions and fee support.
- **Human escalation:** create and track support tickets. Public tracking deliberately hides personal details.
- **Health + API docs:** `/api/health` and interactive Swagger docs at `/docs`.

## Run locally (Windows PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env`, paste your Gemini API key after `GEMINI_API_KEY=`, then run:

```powershell
uvicorn app:app --reload
```

Open `http://127.0.0.1:8000` and API docs at `http://127.0.0.1:8000/docs`.

### Get a Gemini API key

1. Open [Google AI Studio](https://aistudio.google.com/apikey).
2. Create an API key for a Gemini API project.
3. Add it as `GEMINI_API_KEY` in `.env` locally or as a secret environment variable in Render.
4. Never put the key in frontend JavaScript, commit it to GitHub, or share it in a screenshot.

If Gemini is not configured, the app falls back to local document retrieval. Gemini API quotas and availability depend on Google's current project/tier limits.

## Free deployment on Render

1. Create a GitHub repository and upload the contents of this project folder (not the ZIP itself).
2. Push the code to the repository's `main` branch.
3. In [Render](https://render.com/), choose **New → Web Service**, connect that repository, and select the **Free** instance type.
4. Use these settings (also defined in `render.yaml`):
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
   - Health check path: `/api/health`
5. In Render → Environment, add `GEMINI_API_KEY` as a secret and optionally `GEMINI_MODEL=gemini-2.5-flash`.
6. Deploy. Open the generated `https://<your-service>.onrender.com` URL. Test `/api/health` and `/docs`.

Render free web services sleep after 15 minutes without traffic and can take about a minute to wake. Their local filesystem is ephemeral: SQLite tickets and uploaded documents can be lost after restarts, spin-downs or redeploys. This is acceptable for a hackathon demo; use a managed persistent database/storage and authentication before real student use. Free Render Postgres currently has a 30-day expiry, so check current terms before relying on it for long-term storage.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Backend, Gemini and database status |
| POST | `/api/chat` | Grounded multilingual AI question answering |
| GET | `/api/scholarships` | Curated official scholarship directory |
| POST | `/api/opportunities` | Profile-based potential opportunity shortlist |
| POST | `/api/checklist` | Process checklist, optionally translated |
| POST | `/api/documents` | Upload PDF/TXT/MD for retrieval (multipart field `file`) |
| GET | `/api/documents` | List indexed documents |
| POST | `/api/tickets` | Create a human-support request |
| GET | `/api/tickets/{ticket_id}` | Track ticket status without exposing personal details |

Example chat request:

```json
{
  "question": "What is the attendance requirement?",
  "language": "English",
  "student_context": {"study_level": "Diploma", "state": "Maharashtra"}
}
```

## Demo script for judges (3 minutes)

1. Open Overview and show the system status card.
2. Ask the AI Assistant: "What is the attendance requirement?" Show the source title.
3. Upload a college circular PDF, then ask a question that can only be answered from that circular.
4. Switch to Marathi and ask the same question to demonstrate accessibility.
5. Open Scholarships, select Maharashtra + Diploma, and show the potential-match shortlist with official links.
6. Generate a scholarship checklist and tick off steps.
7. Create a support ticket and track its ID.
8. Open `/docs` to demonstrate the live REST API.

## Important limitations and responsible-use notes

- Starter institutional policies are sample demo content. Replace them with institution-approved public documents before judging or real deployment.
- Retrieval is a lightweight lexical chunk ranker, not a vector database. For a larger corpus, upgrade to embeddings + a vector store and show page/section-level citations.
- Scholarship listings are a small curated directory, not a live scholarship API. Always verify deadlines and criteria on official portals.
- Ticket creation stores requests but does not email or notify actual college staff. Add an authenticated staff dashboard and notification workflow for real escalation.
- This MVP has no student login, role-based access, CAPTCHA, rate limiting, or encrypted database. Do not collect sensitive student information or use it as a production student-record system.
- On Render Free, local SQLite storage is ephemeral. Keep only synthetic demo tickets and public documents in the hackathon instance.
