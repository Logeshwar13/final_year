# FocusLearn: Agentic AI-Based Adaptive Learning Platform

**FocusLearn** is an Agentic AI-powered adaptive learning platform designed for special education learners (ASD, ADHD, and Down syndrome). It combines real-time visual attention tracking, facial emotion recognition, spatio-temporal engagement scoring, and closed-loop micro-interventions with dedicated dashboards for **Students**, **Teachers**, and **Parents**.

---

## Architecture — 4 Autonomous Agents

| Agent | Module | Responsibility |
| :--- | :--- | :--- |
| **AMA** (Attention Monitoring Agent) | `backend/app/agents/attention_agent.py` | RetinaFace + MediaPipe FaceLandmarker (478 landmarks) for EAR, PnP head pose, iris gaze tracking, and ASD baseline calibration. |
| **AEA** (Emotion Analysis Agent) | `backend/app/agents/emotion_agent.py` | Swin-Tiny / FER-ViT models mapped to 5 pedagogical states (`Happy`, `Neutral`, `Bored`, `Confused`, `Frustrated`) with 3-second temporal smoothing. |
| **EAA** (Engagement Assessment Agent) | `backend/app/agents/engagement_agent.py` | `DTransformer` (`PANet` + `STformer`) fusing attention telemetry and affect into a `0–100` engagement score. |
| **IDA** (Intervention Decision Agent) | `backend/app/agents/intervention_agent.py` | Deploys state-matched micro-interventions (`CALMING_PAUSE`, `SIMPLIFIED_VISUAL_EXPLANATION`, `INTERACTIVE_ANIMATION`, `EDUCATIONAL_MINI_GAME`, `SENSORY_BREAK`). |

---

## Key Features

- **Role-Based Authentication (Supabase):** Direct email & password Sign In and Sign Up for **Student**, **Teacher**, and **Parent** roles (parents can search and link a student from Supabase).
- **Student Portal (Kid-Friendly Theme):** Interactive lessons, animated vector animal buddies (`CartoonOwl`, `CartoonPanda`, `CartoonFox`, `CartoonTurtle`), confetti rewards, live webcam monitoring, dedicated **Live Class Room** page, and manual **Break Time**.
- **Teacher Console:** **All Students Roster** (latest student first, filter, view all), real-time KPI cards, **Line / Bar / Pie** telemetry charts, **Intervention Audit Log**, and a modal **Schedule Class / 1-on-1 Meeting** tool with start/end date & time and delete access.
- **Parent & IEP Portal:** Weekly engagement digest, emotion distribution, personalized recommendations (with optional Groq LLM support), and printable **Export IEP PDF**.
- **Mobile PWA Ready:** Responsive layout with role-specific bottom navigation tabs.
- **Supabase Database:** Stores `users`, `students`, `learning_sessions`, `telemetry_logs`, `interventions`, `scheduled_meetings`, and `iep_reports` (`supabase/schema.sql`).

---

## Tech Stack

- **Frontend:** React 18, Vite, Tailwind CSS v4, Framer Motion, Lucide React, Canvas Confetti
- **Backend:** FastAPI, Uvicorn, WebSockets, PyTorch, MediaPipe, OpenCV, RetinaFace, Transformers, Timm
- **Database:** Supabase (PostgreSQL / PostgREST)

---

## Local Setup

### 1. Environment Variables
Copy `.env.example` to `.env` in the project root and fill in your credentials:
```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
GROQ_API_KEY=your_optional_groq_key
```

### 2. Backend (FastAPI)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Open **`http://localhost:5173`**.

---

## Deployment (Vercel)

1. Push this repo to GitHub (`https://github.com/Logeshwar13/final_year.git`).
2. In **Vercel**, click **Add New → Project** and import `Logeshwar13/final_year`.
3. Set **Root Directory** to `frontend`.
4. Set **Framework Preset** to `Vite`, **Build Command** to `npm run build`, and **Output Directory** to `dist`.
5. Click **Deploy**.
   *(For the FastAPI ML backend, deploy `backend/` separately on a Python host such as Render, Railway, or Hugging Face Spaces and update the frontend API/WS base URL.)*
