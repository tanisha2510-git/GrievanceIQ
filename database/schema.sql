-- schema.sql
-- PURPOSE: SQLite database schema for GrievanceIQ.
-- Creates tables for:
--   1. users
--   2. complaints (with aggregated demo location, language, and resolution quality signals)
--   3. ai_analyses (with root-cause verification & officer recommendation feedback)
--   4. preventive_interventions

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    department TEXT DEFAULT 'General Administration',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'In Progress', 'Resolved')),
    department TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT 'General Zone (Demo)',
    language TEXT NOT NULL DEFAULT 'English',
    submitted_by TEXT NOT NULL DEFAULT 'Anonymous',
    user_id INTEGER,
    is_repeat INTEGER NOT NULL DEFAULT 0 CHECK (is_repeat IN (0, 1)),
    reopened_count INTEGER NOT NULL DEFAULT 0,
    post_resolution_repeat INTEGER NOT NULL DEFAULT 0 CHECK (post_resolution_repeat IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS ai_analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL,
    predicted_category TEXT,
    classification_reason TEXT DEFAULT '',
    root_cause TEXT DEFAULT '',
    root_cause_hypotheses TEXT DEFAULT '[]',
    root_cause_confidence TEXT DEFAULT '',
    root_cause_source TEXT DEFAULT '',
    recommendations_json TEXT DEFAULT '[]',
    verification_status TEXT NOT NULL DEFAULT 'Pending' CHECK (verification_status IN ('Pending', 'Verified', 'Rejected')),
    admin_feedback TEXT DEFAULT '',
    verified_by TEXT DEFAULT '',
    verified_at TEXT DEFAULT '',
    recommendation_decision TEXT NOT NULL DEFAULT 'Pending' CHECK (recommendation_decision IN ('Pending', 'Accepted', 'Rejected', 'Modified')),
    recommendation_feedback TEXT DEFAULT '',
    language_note TEXT DEFAULT '',
    summary TEXT DEFAULT '',
    confidence_score REAL DEFAULT 0.0,
    similar_complaint_ids TEXT DEFAULT '',
    similarity_details TEXT DEFAULT '[]',
    repeat_pattern_summary TEXT DEFAULT '',
    analysis_source TEXT DEFAULT 'AI (Gemini)',
    analyzed_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (complaint_id) REFERENCES complaints (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS preventive_interventions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL,
    analysis_id INTEGER,
    department TEXT NOT NULL,
    category TEXT DEFAULT '',
    action_title TEXT NOT NULL,
    recommendation TEXT NOT NULL,
    prevention_mechanism TEXT DEFAULT '',
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK (priority IN ('Low', 'Medium', 'High')),
    status TEXT NOT NULL DEFAULT 'Planned' CHECK (status IN ('Planned', 'In Progress', 'Completed')),
    source TEXT DEFAULT 'Admin-Created',
    intervention_date TEXT NOT NULL DEFAULT (date('now')),
    completed_at TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (complaint_id) REFERENCES complaints (id) ON DELETE CASCADE,
    FOREIGN KEY (analysis_id) REFERENCES ai_analyses (id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints (status);
CREATE INDEX IF NOT EXISTS idx_complaints_category ON complaints (category);
CREATE INDEX IF NOT EXISTS idx_complaints_department ON complaints (department);
CREATE INDEX IF NOT EXISTS idx_complaints_location ON complaints (location);
CREATE INDEX IF NOT EXISTS idx_complaints_created_at ON complaints (created_at);
CREATE INDEX IF NOT EXISTS idx_ai_analyses_complaint_id ON ai_analyses (complaint_id);
CREATE INDEX IF NOT EXISTS idx_interventions_complaint_id ON preventive_interventions (complaint_id);
CREATE INDEX IF NOT EXISTS idx_interventions_status ON preventive_interventions (status);
