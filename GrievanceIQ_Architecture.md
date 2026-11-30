# 🧠 GrievanceIQ — Project Architecture

> **Status:** Awaiting approval before any code is written.
> **Stack:** Python Flask · HTML/CSS/JS · SQLite · Gemini API · Chart.js

---

## 📁 Complete Folder Structure

```
GrievanceIQ/
│
├── 📄 app.py                        ← Main entry point. Starts the Flask server.
├── 📄 config.py                     ← All settings: API keys, DB path, secret keys.
├── 📄 requirements.txt              ← List of all Python packages needed.
├── 📄 .env                          ← Secret keys (never share this file publicly).
├── 📄 .gitignore                    ← Tells Git which files to ignore (e.g., .env).
├── 📄 README.md                     ← Project description and setup instructions.
│
├── 📁 backend/                      ← All Python/server-side logic lives here.
│   ├── 📄 __init__.py               ← Makes 'backend' a Python package.
│   │
│   ├── 📁 routes/                   ← URL endpoints (what happens when a URL is visited).
│   │   ├── 📄 __init__.py
│   │   ├── 📄 auth_routes.py        ← Login, logout, session handling.
│   │   ├── 📄 complaint_routes.py   ← Submit, view, update, delete complaints.
│   │   ├── 📄 dashboard_routes.py   ← Admin dashboard page and its data.
│   │   └── 📄 analytics_routes.py   ← Charts, stats, and report data.
│   │
│   ├── 📁 models/                   ← Database table definitions (what data looks like).
│   │   ├── 📄 __init__.py
│   │   ├── 📄 complaint.py          ← Complaint table: ID, text, category, status, date.
│   │   ├── 📄 user.py               ← User table: name, email, role (admin/user).
│   │   └── 📄 analysis.py           ← AI analysis results stored per complaint.
│   │
│   ├── 📁 services/                 ← Business logic (the "brain" of the app).
│   │   ├── 📄 __init__.py
│   │   ├── 📄 complaint_service.py  ← CRUD operations: create, read, update, delete.
│   │   ├── 📄 analytics_service.py  ← Calculates stats, trends, repeat counts.
│   │   └── 📄 repeat_detector.py    ← Finds duplicate or similar past complaints.
│   │
│   └── 📁 utils/                    ← Small helper functions used across the app.
│       ├── 📄 __init__.py
│       ├── 📄 helpers.py            ← Date formatting, text cleanup, etc.
│       └── 📄 validators.py         ← Input validation (is the email valid? is text empty?).
│
├── 📁 ai/                           ← Everything related to Gemini AI integration.
│   ├── 📄 __init__.py
│   ├── 📄 gemini_client.py          ← Sets up and connects to the Gemini API.
│   ├── 📄 classifier.py             ← Sends complaint text → gets category from AI.
│   ├── 📄 root_cause_analyzer.py    ← Sends complaint data → gets root cause from AI.
│   ├── 📄 recommendation_engine.py  ← Gets preventive action suggestions from AI.
│   └── 📄 prompt_templates.py       ← All AI prompt text stored neatly in one place.
│
├── 📁 database/                     ← Database file and setup scripts.
│   ├── 📄 grievanceiq.db            ← The actual SQLite database file (auto-created).
│   ├── 📄 schema.sql                ← SQL script to create all tables from scratch.
│   └── 📄 seed_data.py              ← Fills the DB with fake sample data for testing.
│
├── 📁 frontend/                     ← All HTML pages, styles, and JavaScript.
│   │
│   ├── 📁 templates/                ← HTML files (Flask looks here for pages).
│   │   ├── 📄 base.html             ← Master layout: navbar, footer, shared CSS/JS links.
│   │   ├── 📄 index.html            ← Home / landing page.
│   │   ├── 📄 login.html            ← Login page.
│   │   │
│   │   ├── 📁 complaint/            ← Complaint-related pages.
│   │   │   ├── 📄 submit.html       ← Form to submit a new complaint.
│   │   │   ├── 📄 list.html         ← Table listing all complaints.
│   │   │   └── 📄 detail.html       ← Full details of one complaint + AI analysis.
│   │   │
│   │   └── 📁 dashboard/            ← Admin-only pages.
│   │       ├── 📄 overview.html     ← Main admin dashboard with summary cards.
│   │       ├── 📄 analytics.html    ← Charts and graphs (Chart.js lives here).
│   │       └── 📄 repeat_monitor.html ← Shows complaints flagged as repeats.
│   │
│   └── 📁 static/                   ← CSS, JavaScript, and images (not dynamic).
│       │
│       ├── 📁 css/                  ← All stylesheet files.
│       │   ├── 📄 main.css          ← Global styles (fonts, colors, layout).
│       │   ├── 📄 dashboard.css     ← Styles specific to the dashboard pages.
│       │   └── 📄 complaint.css     ← Styles for complaint forms and tables.
│       │
│       ├── 📁 js/                   ← All JavaScript files.
│       │   ├── 📄 main.js           ← General JS (alerts, toggles, utilities).
│       │   ├── 📄 charts.js         ← Chart.js chart definitions and data loading.
│       │   ├── 📄 complaint.js      ← JS for complaint form submission and filtering.
│       │   └── 📄 dashboard.js      ← JS for loading live stats into the dashboard.
│       │
│       └── 📁 images/              ← Logo, icons, and any image assets.
│           └── 📄 logo.png          ← GrievanceIQ logo.
│
└── 📁 tests/                        ← All test files to verify the app works correctly.
    ├── 📄 __init__.py
    ├── 📄 test_complaints.py        ← Tests for complaint submission and retrieval.
    ├── 📄 test_ai.py                ← Tests for AI classification and analysis calls.
    └── 📄 test_analytics.py         ← Tests for stat calculations and repeat detection.
```

---

## 🗂️ Structure Explained by Category

### 1. 🖥️ Backend Structure (`backend/`)

| Folder | Purpose |
|---|---|
| `routes/` | Defines all URLs (like `/submit`, `/dashboard`). Each route file groups related URLs together. |
| `models/` | Defines what your database tables look like in Python code. |
| `services/` | Contains the actual logic — what happens when a complaint is submitted, how repeats are found. |
| `utils/` | Small reusable helper functions that multiple files share. |

### 2. 🌐 Frontend Structure (`frontend/`)

| Folder | Purpose |
|---|---|
| `templates/` | HTML pages that Flask will render and send to the browser. |
| `static/css/` | Stylesheets that control how the pages look. |
| `static/js/` | JavaScript for interactivity, Chart.js graphs, and API calls. |
| `static/images/` | Logo and other visual assets. |

### 3. 🗄️ Database Structure (`database/`)

| File | Purpose |
|---|---|
| `grievanceiq.db` | The actual database — a single file that stores all your data. |
| `schema.sql` | The blueprint for your database tables, written in SQL. |
| `seed_data.py` | Populates the DB with sample complaints so you can test without real data. |

### 4. 🤖 AI Integration Structure (`ai/`)

| File | Purpose |
|---|---|
| `gemini_client.py` | The connection layer — initializes the Gemini API once, reused everywhere. |
| `classifier.py` | Takes a complaint and asks Gemini: *"What category does this belong to?"* |
| `root_cause_analyzer.py` | Asks Gemini: *"Why is this complaint happening? What is the root cause?"* |
| `recommendation_engine.py` | Asks Gemini: *"How can we prevent this from happening again?"* |
| `prompt_templates.py` | All AI prompts written carefully in one file — easy to update without touching other code. |

### 5. ⚙️ Configuration Files (root level)

| File | Purpose |
|---|---|
| `app.py` | The main file you run to start the application (`python app.py`). |
| `config.py` | Stores all configuration: database path, debug mode, Gemini API key variable name. |
| `requirements.txt` | A list like `flask`, `google-generativeai` — pip reads this to install everything. |
| `.env` | Stores secrets like your actual Gemini API key. **Never commit this to GitHub.** |
| `.gitignore` | Tells Git to ignore `.env`, `__pycache__`, `*.db`, etc. |
| `README.md` | Instructions for anyone (including future you) on how to set up and run the project. |

### 6. 🧪 Testing Structure (`tests/`)

| File | Purpose |
|---|---|
| `test_complaints.py` | Verifies complaint submission, listing, and updating work correctly. |
| `test_ai.py` | Checks that the AI module returns a valid response without crashing. |
| `test_analytics.py` | Confirms stats and repeat detection logic produce correct results. |

---

## 🔄 How Data Flows Through the App

```
User fills form (submit.html)
        ↓
complaint_routes.py receives the request
        ↓
complaint_service.py saves it to grievanceiq.db
        ↓
ai/classifier.py → Gemini API → returns category
        ↓
ai/root_cause_analyzer.py → Gemini API → returns root cause
        ↓
repeat_detector.py checks for similar past complaints
        ↓
Result shown on detail.html
        ↓
Admin sees everything summarized on dashboard/overview.html
        ↓
analytics_routes.py feeds data to Chart.js on analytics.html
```

---

> ✅ **Ready for your approval.** Once you say **"approved"**, we'll move to the next step: setting up the environment and creating this structure on disk.
