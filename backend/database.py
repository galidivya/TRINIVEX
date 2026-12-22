"""SQLite database schema and connection helpers for TRINIVEX BY STARKTECH."""

import os
import sqlite3
from pathlib import Path

DB_PATH = os.environ.get(
    "TRINIVEX_DB_PATH",
    str(Path(__file__).resolve().parent / "trinivex.db"),
)


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('student', 'teacher')),
    is_demo INTEGER NOT NULL DEFAULT 0,
    avatar_initials TEXT NOT NULL,
    grade_level TEXT DEFAULT 'Undergraduate',
    learning_goal TEXT DEFAULT 'Master Core STEM Concepts',
    preferred_difficulty TEXT DEFAULT 'adaptive',
    onboarded INTEGER DEFAULT 0,
    streak_days INTEGER DEFAULT 0,
    xp_points INTEGER DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sessions_auth (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    accent_color TEXT NOT NULL,
    icon_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS concepts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    bkt_p_l0 REAL NOT NULL DEFAULT 0.35,
    bkt_p_t REAL NOT NULL DEFAULT 0.14,
    bkt_p_g REAL NOT NULL DEFAULT 0.22,
    bkt_p_s REAL NOT NULL DEFAULT 0.10,
    prerequisite_code TEXT,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS misconceptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    concept_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    why_it_happens TEXT NOT NULL,
    corrective_tip TEXT NOT NULL,
    severity_base REAL NOT NULL DEFAULT 0.7,
    FOREIGN KEY (concept_id) REFERENCES concepts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    concept_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    difficulty TEXT NOT NULL CHECK(difficulty IN ('easy', 'medium', 'hard')),
    difficulty_value REAL NOT NULL,
    question_text TEXT NOT NULL,
    options_json TEXT NOT NULL,
    correct_option TEXT NOT NULL,
    explanation TEXT NOT NULL,
    distractor_misconceptions_json TEXT NOT NULL,
    tags TEXT DEFAULT '',
    FOREIGN KEY (concept_id) REFERENCES concepts(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER,
    mode TEXT NOT NULL DEFAULT 'adaptive',
    status TEXT NOT NULL DEFAULT 'in_progress' CHECK(status IN ('in_progress', 'completed')),
    target_questions INTEGER NOT NULL DEFAULT 10,
    correct_count INTEGER NOT NULL DEFAULT 0,
    answered_count INTEGER NOT NULL DEFAULT 0,
    avg_information_gain REAL NOT NULL DEFAULT 0.0,
    current_concept_id INTEGER,
    explicit_concept_id INTEGER,
    current_difficulty TEXT NOT NULL DEFAULT 'easy',
    concept_sequence_count INTEGER NOT NULL DEFAULT 0,
    concept_correct_streak INTEGER NOT NULL DEFAULT 0,
    sequence_target INTEGER NOT NULL DEFAULT 6,
    pending_question_id INTEGER,
    pending_selection_json TEXT,
    option_order_json TEXT,
    delivery_token TEXT,
    in_remediation INTEGER NOT NULL DEFAULT 0,
    concept_history_json TEXT NOT NULL DEFAULT '[]',
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    completed_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    FOREIGN KEY (current_concept_id) REFERENCES concepts(id) ON DELETE SET NULL,
    FOREIGN KEY (explicit_concept_id) REFERENCES concepts(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    assessment_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    concept_id INTEGER NOT NULL,
    selected_option TEXT NOT NULL,
    displayed_selected_option TEXT,
    displayed_correct_option TEXT,
    is_correct INTEGER NOT NULL,
    response_time_sec REAL DEFAULT 18.0,
    mastery_before REAL NOT NULL,
    mastery_after REAL NOT NULL,
    predicted_p_correct REAL NOT NULL,
    uncertainty_before REAL NOT NULL,
    uncertainty_after REAL NOT NULL,
    information_gain REAL NOT NULL DEFAULT 0.0,
    misconception_id INTEGER,
    engine_trace_json TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE,
    FOREIGN KEY (concept_id) REFERENCES concepts(id) ON DELETE CASCADE,
    FOREIGN KEY (misconception_id) REFERENCES misconceptions(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS student_mastery (
    user_id INTEGER NOT NULL,
    concept_id INTEGER NOT NULL,
    mastery_prob REAL NOT NULL DEFAULT 0.35,
    uncertainty REAL NOT NULL DEFAULT 0.93,
    attempts_count INTEGER NOT NULL DEFAULT 0,
    correct_count INTEGER NOT NULL DEFAULT 0,
    is_assessed INTEGER NOT NULL DEFAULT 0,
    learning_state TEXT NOT NULL DEFAULT 'not_assessed',
    current_difficulty TEXT NOT NULL DEFAULT 'easy',
    consecutive_correct INTEGER NOT NULL DEFAULT 0,
    consecutive_wrong INTEGER NOT NULL DEFAULT 0,
    remediation_active INTEGER NOT NULL DEFAULT 0,
    remediation_progress INTEGER NOT NULL DEFAULT 0,
    remediation_reviewed INTEGER NOT NULL DEFAULT 0,
    sequence_count INTEGER NOT NULL DEFAULT 0,
    hard_correct_count INTEGER NOT NULL DEFAULT 0,
    remediation_question_id INTEGER,
    remediation_cycle_after_id INTEGER NOT NULL DEFAULT 0,
    remediation_misconception_id INTEGER,
    last_updated TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, concept_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (concept_id) REFERENCES concepts(id) ON DELETE CASCADE,
    FOREIGN KEY (remediation_misconception_id) REFERENCES misconceptions(id) ON DELETE SET NULL
);

-- A bookmark per subject and a pending delivery per topic keep switching lossless.
CREATE TABLE IF NOT EXISTS student_subject_focus (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    concept_id INTEGER NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, subject_id)
);

CREATE TABLE IF NOT EXISTS student_topic_pending (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    concept_id INTEGER NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    selection_json TEXT NOT NULL,
    option_order_json TEXT,
    PRIMARY KEY (user_id, concept_id)
);

CREATE TABLE IF NOT EXISTS mastery_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    concept_id INTEGER NOT NULL,
    mastery_prob REAL NOT NULL,
    uncertainty REAL NOT NULL,
    event_type TEXT NOT NULL DEFAULT 'response',
    recorded_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (concept_id) REFERENCES concepts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS detected_misconceptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    misconception_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    assessment_id INTEGER,
    occurrences INTEGER NOT NULL DEFAULT 1,
    resolved INTEGER NOT NULL DEFAULT 0,
    last_detected_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (misconception_id) REFERENCES misconceptions(id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE,
    FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS achievements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    badge_code TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    accent TEXT NOT NULL DEFAULT 'blue',
    earned_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, badge_code),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS teacher_roster (
    teacher_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY(teacher_id, student_id)
);

CREATE INDEX IF NOT EXISTS idx_responses_user ON responses(user_id);
CREATE INDEX IF NOT EXISTS idx_responses_concept ON responses(concept_id);
CREATE INDEX IF NOT EXISTS idx_mastery_history_user ON mastery_history(user_id);
CREATE INDEX IF NOT EXISTS idx_detected_misc_user ON detected_misconceptions(user_id);
CREATE INDEX IF NOT EXISTS idx_questions_concept ON questions(concept_id);
"""


def _table_columns(conn: sqlite3.Connection, table: str) -> set:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {row["name"] for row in rows}


def _migrate_schema(conn: sqlite3.Connection) -> None:
    """Safely add new assessment continuity/remediation columns to existing DBs."""
    assess_cols = _table_columns(conn, "assessments")
    assess_additions = [
        ("current_concept_id", "INTEGER"),
        ("explicit_concept_id", "INTEGER"),
        ("current_difficulty", "TEXT NOT NULL DEFAULT 'easy'"),
        ("concept_sequence_count", "INTEGER NOT NULL DEFAULT 0"),
        ("concept_correct_streak", "INTEGER NOT NULL DEFAULT 0"),
        ("sequence_target", "INTEGER NOT NULL DEFAULT 6"),
        ("pending_question_id", "INTEGER"),
        ("pending_selection_json", "TEXT"),
        ("option_order_json", "TEXT"),
        ("delivery_token", "TEXT"),
        ("in_remediation", "INTEGER NOT NULL DEFAULT 0"),
        ("concept_history_json", "TEXT NOT NULL DEFAULT '[]'"),
    ]
    for col, col_def in assess_additions:
        if col not in assess_cols:
            conn.execute(f"ALTER TABLE assessments ADD COLUMN {col} {col_def}")

    # Only exact pre-existing seeded identities are marked as demo, not all
    # addresses with the same domain. New teacher access uses an explicit roster.
    if "is_demo" not in _table_columns(conn, "users"):
        conn.execute("ALTER TABLE users ADD COLUMN is_demo INTEGER NOT NULL DEFAULT 0")
        seeded = [
            ("Aarav Sharma","aarav.demo"), ("Meera Nair","meera.nair"),
            ("Rohan Verma","rohan.verma"), ("Ananya Rao","ananya.rao"),
            ("Kabir Patel","kabir.patel"), ("Diya Reddy","diya.reddy"),
            ("Vikram Iyer","vikram.iyer"), ("Sneha Joshi","sneha.joshi"),
            ("Aditya Menon","aditya.menon"), ("Ishita Gupta","ishita.gupta"),
            ("Nikhil Das","nikhil.das"), ("Priya Kulkarni","priya.k"),
            ("Dr. Kavya Rao","dr.kavya"), ("Prof. Arjun Sen","arjun.sen")
        ]
        for name, local in seeded:
            conn.execute("UPDATE users SET is_demo=1 WHERE name=? AND email=?", (name,local+"@trinivex.ai"))
    for table, cols in {
        "student_topic_pending":[("option_order_json","TEXT")],
        "responses":[("displayed_selected_option","TEXT"),("displayed_correct_option","TEXT")],
    }.items():
        existing = _table_columns(conn,table)
        for col, spec in cols:
            if col not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {spec}")

    # Demo teachers get demo students only. A real educator must be assigned
    # students by the server operator (never by self signup).
    conn.execute("""INSERT OR IGNORE INTO teacher_roster(teacher_id,student_id)
        SELECT t.id,s.id FROM users t CROSS JOIN users s
        WHERE t.role='teacher' AND t.is_demo=1 AND s.role='student' AND s.is_demo=1""")
    conn.execute("""DELETE FROM teacher_roster WHERE teacher_id IN (SELECT id FROM users WHERE is_demo=1)
        AND student_id IN (SELECT id FROM users WHERE is_demo=0)""")

    sm_cols = _table_columns(conn, "student_mastery")
    migrated_sm = False
    sm_additions = [
        ("is_assessed", "INTEGER NOT NULL DEFAULT 0"),
        ("learning_state", "TEXT NOT NULL DEFAULT 'not_assessed'"),
        ("current_difficulty", "TEXT NOT NULL DEFAULT 'easy'"),
        ("consecutive_correct", "INTEGER NOT NULL DEFAULT 0"),
        ("consecutive_wrong", "INTEGER NOT NULL DEFAULT 0"),
        ("remediation_active", "INTEGER NOT NULL DEFAULT 0"),
        ("remediation_progress", "INTEGER NOT NULL DEFAULT 0"),
        ("remediation_reviewed", "INTEGER NOT NULL DEFAULT 0"),
        ("sequence_count", "INTEGER NOT NULL DEFAULT 0"),
        ("hard_correct_count", "INTEGER NOT NULL DEFAULT 0"),
        ("remediation_question_id", "INTEGER"),
        ("remediation_cycle_after_id", "INTEGER NOT NULL DEFAULT 0"),
        ("remediation_misconception_id", "INTEGER"),
    ]
    for col, col_def in sm_additions:
        if col not in sm_cols:
            conn.execute(f"ALTER TABLE student_mastery ADD COLUMN {col} {col_def}")
            migrated_sm = migrated_sm or col == "is_assessed"

    # Ensure backfill runs cleanly for any existing DB rows where is_assessed is unset on answered rows
    needs_backfill = conn.execute(
        "SELECT 1 FROM student_mastery WHERE attempts_count > 0 AND is_assessed = 0 LIMIT 1"
    ).fetchone()
    if migrated_sm or needs_backfill:
        conn.execute(
            "UPDATE student_mastery SET is_assessed = 0, learning_state = 'not_assessed', current_difficulty = 'easy', remediation_active = 0 WHERE attempts_count = 0"
        )
        # Only rows missing assessed state require backfill; do not rewrite
        # legitimate progress in other concepts on future server starts.
        rows = conn.execute(
            "SELECT user_id, concept_id, mastery_prob FROM student_mastery WHERE attempts_count > 0 AND is_assessed=0"
        ).fetchall()
        conn.execute("UPDATE student_mastery SET is_assessed=1 WHERE attempts_count>0 AND is_assessed=0")
        for r in rows:
            uid, cid, prob = int(r["user_id"]), int(r["concept_id"]), float(r["mastery_prob"])
            active_misc = conn.execute(
                """SELECT dm.misconception_id FROM detected_misconceptions dm
                   JOIN misconceptions m ON m.id = dm.misconception_id
                   WHERE dm.user_id = ? AND m.concept_id = ? AND dm.resolved = 0
                   ORDER BY dm.occurrences DESC LIMIT 1""",
                (uid, cid),
            ).fetchone()
            if prob >= 0.80:
                state = "mastered"
                diff = "hard"
                rem = 0
                rem_id = None
            elif active_misc:
                state = "remediation"
                diff = "easy"
                rem = 1
                rem_id = int(active_misc["misconception_id"])
            elif prob >= 0.50:
                state = "developing"
                diff = "medium"
                rem = 0
                rem_id = None
            else:
                state = "learning"
                diff = "easy"
                rem = 0
                rem_id = None
            conn.execute(
                """UPDATE student_mastery
                   SET learning_state = ?, current_difficulty = ?, remediation_active = ?,
                       remediation_misconception_id = ?
                   WHERE user_id = ? AND concept_id = ?""",
                (state, diff, rem, rem_id, uid, cid),
            )


    if "sequence_count" not in sm_cols:
        # Existing mastery and counters are retained. Derive new state from
        # actual historical responses, not a fabricated initial percentage.
        for row in conn.execute("SELECT * FROM student_mastery WHERE attempts_count > 0").fetchall():
            uid, cid = row["user_id"], row["concept_id"]
            history = conn.execute(
                """SELECT r.is_correct, r.question_id, q.difficulty FROM responses r
                   JOIN questions q ON q.id=r.question_id WHERE r.user_id=? AND r.concept_id=?
                   ORDER BY r.id DESC""", (uid,cid)).fetchall()
            streak = 0
            for event in history:
                if not event["is_correct"]:
                    break
                streak += 1
            hard = sum(1 for event in history if event["is_correct"] and event["difficulty"] == "hard")
            last_wrong = next((e["question_id"] for e in history if not e["is_correct"]), None)
            conn.execute("""UPDATE student_mastery SET sequence_count=?, hard_correct_count=?,
                remediation_question_id=?, remediation_reviewed=0 WHERE user_id=? AND concept_id=?""",
                (min(streak, 6), hard, last_wrong, uid, cid))
    conn.execute("UPDATE assessments SET sequence_target=6 WHERE status='in_progress' AND sequence_target<6")
    # Preserve old sessions including their response history; resume the newest.
    conn.execute("""UPDATE assessments SET status='completed', completed_at=COALESCE(completed_at, datetime('now'))
        WHERE status='in_progress' AND id NOT IN
        (SELECT MAX(id) FROM assessments WHERE status='in_progress' GROUP BY user_id)""")

    # Additive migration; preserve existing current delivery and last topic in
    # each subject. Existing bookmarks always take precedence on subsequent boots.
    conn.execute("""INSERT OR IGNORE INTO student_subject_focus(user_id, subject_id, concept_id)
        SELECT a.user_id,c.subject_id,c.id FROM assessments a JOIN concepts c ON c.id=a.current_concept_id
        ORDER BY a.id DESC""")
    conn.execute("""INSERT OR IGNORE INTO student_subject_focus(user_id, subject_id, concept_id)
        SELECT r.user_id,c.subject_id,c.id FROM responses r JOIN concepts c ON c.id=r.concept_id
        ORDER BY r.id DESC""")
    conn.execute("""INSERT OR IGNORE INTO student_topic_pending(user_id,concept_id,question_id,selection_json)
        SELECT a.user_id,a.current_concept_id,a.pending_question_id,a.pending_selection_json
        FROM assessments a JOIN questions q ON q.id=a.pending_question_id AND q.concept_id=a.current_concept_id
        WHERE a.status='in_progress' AND a.pending_selection_json IS NOT NULL""")


def init_db() -> None:
    conn = get_db()
    try:
        conn.executescript(SCHEMA_SQL)
        _migrate_schema(conn)
        conn.commit()
    finally:
        conn.close()
