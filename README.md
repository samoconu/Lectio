# Lectio — Personal AI Academic Assistant

Lectio is a modular-monolith academic assistant built for Concordia University coursework, engineered for desktop and mobile (PWA) access.

## Features

- **Concordia Moodle Sync:** Official Moodle Mobile REST API connector (courses, published-date-sorted materials, announcements, assignments, calendar events, section mute filters, and stale-file update detection).
- **AI Document Intelligence (Gemini):** On-demand PDF/PPTX/DOCX extraction (with multimodal PDF support for STEM diagrams/equations), SHA-256 caching, deep Course Outline/Syllabus extraction, and human-in-the-loop **Confirmation Inbox** for extracted deadlines.
- **Active Study Engine:** Per-course study modes (`Balanced`, `Theory`, `Math / Problems`), deterministic **FSRS** spaced-repetition flashcards with keyboard shortcuts, **Practice Problem Sheets** with progressive hints & KaTeX worked solutions, and master **Course Formula Sheets**.
- **Grounded "Ask Lectio" & Email Drafter:** Context-grounded Q&A across courses/deadlines/announcements/summaries with source citations, plus a Concordia professor/advisor email drafter using your saved **Student Profile**.
- **Calendar & Security:** Outbound RFC 5545 `.ics` feed (`/api/v1/calendar/feed.ics`), optional single-user signed-cookie authentication, production Docker + Caddy HTTPS config, PostgreSQL backup script, and GitHub Actions CI.

## Local Development (Docker)

1. Copy `.env.example` to `.env` and set `MOODLE_TOKEN` and `GEMINI_API_KEY`.
2. Start PostgreSQL, FastAPI (auto-runs Alembic migrations), and the Vite PWA:
   ```powershell
   docker compose up --build
   ```
3. Open **http://localhost:5173** (API docs at **http://localhost:8000/docs**).

## Production Deployment (PC + Phone HTTPS)

1. Set `LECTIO_ACCESS_PASSWORD`, `LECTIO_SESSION_SECRET`, `ICAL_FEED_TOKEN`, and `LECTIO_DOMAIN` (e.g. `lectio.yourdomain.com`) in `.env`.
2. Run:
   ```bash
   docker compose -f docker-compose.prod.yml up -d --build
   ```
3. Open `https://lectio.yourdomain.com` on your PC or phone and choose **Add to Home Screen** to install the PWA.

## Database Backup

```powershell
.\scripts\backup_db.ps1
```
