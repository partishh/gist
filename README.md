# Gist

> A stateless Telegram group digest and campus update extractor powered by Telethon and Gemini — zero database, zero server-side auth, local-first workspace.

**Live App:** https://gist-steel.vercel.app

---

## Overview

Gist cuts through noisy Telegram group chats by syncing messages directly from selected groups, filtering out conversational chatter, and extracting structured, actionable updates using Gemini. Everything is designed around a **stateless backend**: your Telegram `StringSession`, Gemini API key, and extracted updates stay in your browser's local storage with one-click JSON backup and restore.

## Key Features

- **Stateless Telegram Sync:** Authenticate with Telegram via Telethon (`StringSession`), choose monitored groups/dialogs, and fetch incremental updates or backfill history without storing credentials on a server.
- **AI-Powered Categorization:** Uses `google-genai` (`gemini-3.5-flash-lite` with fallback) and noise prefiltering to classify updates into:
  - **Sections:** `academic`, `events`, `lost_found`
  - **Kinds:** `deadline`, `event`, `info`
- **Local-First Workspace (`localStore.ts`):** All synced updates, completion statuses, edits, and preferences live in browser storage with JSON backup export/import.
- **Dashboard & Filtering:** Includes a Today Summary card, interactive Mini Calendar, Analog Clock widget, search, urgency/attachment filters, sender filtering, and lifecycle grouping.
- **Themeable UI:** Multiple selectable visual themes via the Settings Drawer.

## Tech Stack

- **Frontend (`frontend/`):** React 19, TypeScript, Vite, Tailwind CSS v4, Motion (`motion/react`), Lucide React
- **Backend (`backend/`):** Python, FastAPI, Telethon, `google-genai`, Pydantic
- **Deployment:** Vercel multi-service configuration (`vercel.json`) routing `/api/*` to FastAPI and `/*` to the Vite frontend

## Project Structure

```text
gist/
├── frontend/
│   ├── src/
│   │   ├── components/     # AnalogClockCard, MiniCalendarCard, FilterBar,
│   │   │                   # ConnectionsModal, SettingsDrawer, TodaySummaryCard, UpdateRow
│   │   ├── lib/            # localStore.ts (workspace persistence & backup)
│   │   └── utils/          # grouping.ts
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── main.py         # FastAPI endpoints for Telegram auth, dialogs & sync
│   │   ├── telegram_sync.py# Stateless Telethon client & batch sync pipeline
│   │   ├── gemini_extractor.py # Gemini structured extraction & safeguards
│   │   ├── prefilter.py    # Noise filtering & batch formatting
│   │   └── config.py
│   ├── main.py             # ASGI entrypoint (`app = create_app()`)
│   └── requirements.txt
└── vercel.json
```

## Quick Start

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```
