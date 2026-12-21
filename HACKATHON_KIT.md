# EduAssist AI — Hackathon Demo & Team Kit

## 30-second pitch
EduAssist AI helps students find trusted answers and opportunities without getting blocked by complex notices, language barriers, or unclear administrative processes. Students can ask questions against uploaded institutional documents, receive source-labelled answers, discover potential scholarships, generate process checklists, and raise a trackable request when the system cannot answer safely.

## 3-minute live demo
1. Open the dashboard and point out the service health indicator.
2. Ask: “What is the attendance requirement?” Explain that starter policy is sample content.
3. Upload a public, judge-approved college circular (PDF/TXT/MD).
4. Ask a question answered by that circular; point out the source title.
5. Change language to Hindi or Marathi and ask the same question.
6. Open Opportunities, choose Maharashtra and Undergraduate/Diploma; explain “potential match” is not eligibility confirmation.
7. Generate a scholarship or exam checklist.
8. Create a support ticket and track the returned EDU-xxxxx ID.
9. Open `/docs` and show the REST API.

## Suggested 4-person team split
- Product & pitch lead: problem, impact, user journey, judge Q&A.
- AI/RAG lead: Gemini prompt, document ingestion, retrieval quality, citations.
- Backend lead: FastAPI endpoints, SQLite tickets, validation, deployment.
- Frontend/demo lead: UI, responsive demo, seed documents, live walkthrough.
For a 2-person team, combine Product+Frontend and AI+Backend.

## Architecture
Browser UI → FastAPI REST API → Gemini API for multilingual generation; lexical document chunk retrieval over SQLite-stored text; curated official scholarship directory; checklist generator; SQLite support-ticket store. The assistant is instructed to use retrieved institutional excerpts as the only authority for institutional rules and to escalate when sources are missing.

## Judge-facing honesty / limitations
- Starter policy documents are synthetic demo examples. Replace them with institution-approved documents before presenting factual institutional policy.
- Scholarship records are a curated discovery shortlist, not a live government feed. Confirm current scheme rules and deadlines at official portals.
- Retrieval is lexical chunk ranking, not embeddings/vector search.
- Tickets are stored, but the starter build does not notify college staff.
- Render Free local storage is ephemeral. Use synthetic demo tickets and public documents; do not collect sensitive student data.
- Gemini requires a valid server-side `GEMINI_API_KEY`; without it, the app falls back to local retrieval.

## Environment
Copy `.env.example` to `.env` and set `GEMINI_API_KEY` from Google AI Studio. `GEMINI_MODEL` defaults to `gemini-2.5-flash`; change it only to a model enabled for your project. Never commit `.env` or expose the key in browser code.
