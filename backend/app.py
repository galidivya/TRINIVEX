"""TRINIVEX BY STARKTECH — Flask REST API Backend.

Integrates three independent intelligence engines:
  - STARK: Student Knowledge Prediction (BKT + synthetic LogisticRegression)
  - LOKI: Misconception Detection (rule-based distractor mapping + fingerprinting)
  - STRANGE: Intelligent Question Selection (entropy-based Expected Information Gain)
"""

from __future__ import annotations

import json
import os
import secrets
from werkzeug.exceptions import Forbidden, BadRequest
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from flask import Flask, jsonify, request, g, send_from_directory
from flask_cors import CORS
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db, init_db
from seed_data import seed_database
from transfer_bank import ensure_transfer_questions
from diagnostic_evaluation import evaluate
from item_calibration import annotate_items
from engines.stark_engine import BKTParams, StarkEngine
from engines.loki_engine import LokiEngine
from engines.strange_engine import StrangeEngine

FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Instantiate intelligence engines
stark_engine = StarkEngine()
loki_engine = LokiEngine()
strange_engine = StrangeEngine(stark_engine)
validation_report = {"available":False}


def bootstrap_system() -> None:
    init_db()
    seed_database(force=False)
    ensure_transfer_questions()
    retrain_stark_synthetic_predictor()
    global validation_report
    validation_report=evaluate()


def retrain_stark_synthetic_predictor() -> Dict[str, object]:
    """Fit STARK's secondary LogisticRegression model on local synthetic DB logs."""
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT r.mastery_before, q.difficulty_value, r.is_correct,
                   (SELECT COUNT(*) FROM responses r2
                    WHERE r2.user_id = r.user_id AND r2.concept_id = r.concept_id AND r2.id < r.id) AS prior_attempts
            FROM responses r
            JOIN questions q ON q.id = r.question_id
            JOIN users u ON u.id=r.user_id
            WHERE u.is_demo=1 AND r.engine_trace_json NOT LIKE '%"difficulty_transition"%'
            """
        ).fetchall()
        data = [dict(r) for r in rows]
        return stark_engine.fit_synthetic_predictor(data)
    finally:
        conn.close()


# ---------------- Helper Data Loaders ----------------

def _user_dict(row) -> Dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "role": row["role"],
        "is_demo": bool(row["is_demo"]),
        "avatar_initials": row["avatar_initials"],
        "grade_level": row["grade_level"],
        "learning_goal": row["learning_goal"],
        "preferred_difficulty": row["preferred_difficulty"],
        "onboarded": bool(row["onboarded"]),
        "streak_days": row["streak_days"],
        "xp_points": row["xp_points"],
        "created_at": row["created_at"],
    }


def _initials(name: str) -> str:
    parts = [p for p in name.strip().split() if p]
    if not parts:
        return "TX"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _load_concepts_by_id(conn) -> Tuple[List[Dict], Dict[int, Dict]]:
    rows = conn.execute(
        """
        SELECT c.*, s.name AS subject_name, s.code AS subject_code, s.accent_color
        FROM concepts c
        JOIN subjects s ON s.id = c.subject_id
        ORDER BY s.id, c.id
        """
    ).fetchall()
    lst = [dict(r) for r in rows]
    return lst, {int(c["id"]): c for c in lst}


def _load_questions(conn, learner_id=None) -> List[Dict]:
    rows = conn.execute(
        """
        SELECT q.*, c.name AS concept_name, c.code AS concept_code,
               s.name AS subject_name, s.code AS subject_code, s.accent_color
        FROM questions q
        JOIN concepts c ON c.id = q.concept_id
        JOIN subjects s ON s.id = q.subject_id
        ORDER BY q.id
        """
    ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["options"] = json.loads(d["options_json"])
        d["distractor_map"] = json.loads(d["distractor_misconceptions_json"])
        result.append(d)
    return annotate_items(conn,result,learner_id) if learner_id is not None else result


def _new_order():
    keys = list("ABCD")
    secrets.SystemRandom().shuffle(keys)
    return keys


def _parse_order(raw):
    try:
        order=json.loads(raw) if raw else None
        return order if isinstance(order,list) and sorted(order)==list("ABCD") else None
    except (ValueError, TypeError):
        return None


def _public_question(q: Dict, order=None) -> Dict:
    """Serialize question safely for client assessment delivery (no correct answer leaked)."""
    return {
        "id": q["id"],
        "concept_id": q["concept_id"],
        "concept_name": q.get("concept_name", ""),
        "concept_code": q.get("concept_code", ""),
        "subject_id": q["subject_id"],
        "subject_name": q.get("subject_name", ""),
        "subject_code": q.get("subject_code", ""),
        "accent_color": q.get("accent_color", "#38bdf8"),
        "difficulty": q["difficulty"],
        "difficulty_value": q["difficulty_value"],
        "question_text": q["question_text"],
        "options": {label:q["options"][canonical] for label,canonical in zip("ABCD",order or _new_order())},
    }


def _ensure_student_mastery(conn, user_id: int) -> None:
    concepts = conn.execute("SELECT id, bkt_p_l0 FROM concepts").fetchall()
    for c in concepts:
        exists = conn.execute(
            "SELECT 1 FROM student_mastery WHERE user_id = ? AND concept_id = ?",
            (user_id, c["id"]),
        ).fetchone()
        if not exists:
            # Keep BKT prior strictly internal for probabilistic initialization.
            # Displayed mastery remains "Not Assessed" (None) until attempts_count > 0.
            p0 = float(c["bkt_p_l0"])
            conn.execute(
                """INSERT INTO student_mastery
                   (user_id, concept_id, mastery_prob, uncertainty, attempts_count, correct_count,
                    is_assessed, learning_state, current_difficulty, consecutive_correct,
                    consecutive_wrong, remediation_active, remediation_progress, remediation_misconception_id)
                   VALUES (?, ?, ?, 1.0, 0, 0, 0, 'not_assessed', 'easy', 0, 0, 0, 0, NULL)""",
                (user_id, c["id"], p0),
            )
            conn.execute(
                """INSERT INTO mastery_history (user_id, concept_id, mastery_prob, uncertainty, event_type)
                   VALUES (?, ?, ?, 1.0, 'prior_init')""",
                (user_id, c["id"], p0),
            )


def _load_mastery_rows(conn, user_id: int) -> Tuple[List[Dict], Dict[int, Dict]]:
    _ensure_student_mastery(conn, user_id)
    rows = conn.execute(
        """
        SELECT sm.*, c.code AS concept_code, c.name AS concept_name, c.description AS concept_description,
               c.subject_id, c.bkt_p_l0, c.bkt_p_t, c.bkt_p_g, c.bkt_p_s, c.prerequisite_code,
               s.name AS subject_name, s.code AS subject_code, s.accent_color
        FROM student_mastery sm
        JOIN concepts c ON c.id = sm.concept_id
        JOIN subjects s ON s.id = c.subject_id
        WHERE sm.user_id = ?
        ORDER BY s.id, c.id
        """,
        (user_id,),
    ).fetchall()
    lst = []
    by_id: Dict[int, Dict] = {}
    for r in rows:
        d = dict(r)
        attempts = int(d["attempts_count"])
        is_assessed = attempts > 0
        rem_active = bool(d.get("remediation_active", 0))
        bkt = BKTParams(d["bkt_p_l0"], d["bkt_p_t"], d["bkt_p_g"], d["bkt_p_s"])
        d["is_assessed"] = is_assessed
        d["remediation_active"] = rem_active
        d["remediation_progress"] = int(d.get("remediation_progress", 0))
        d["current_difficulty"] = str(d.get("current_difficulty") or "easy")
        d["consecutive_correct"] = int(d.get("consecutive_correct", 0))
        d["consecutive_wrong"] = int(d.get("consecutive_wrong", 0))
        d["bkt_prior"] = round(float(d["bkt_p_l0"]), 4)
        if not is_assessed:
            d["mastery_prob"] = float(d["bkt_p_l0"])
        d["demonstrated_mastery"] = round(float(d["mastery_prob"]), 4) if is_assessed else None
        d["demonstrated_mastery_pct"] = round(float(d["mastery_prob"]) * 100, 1) if is_assessed else None
        d["learning_state"] = "not_assessed" if not is_assessed else ("remediation" if rem_active else d["learning_state"])
        d["status_label"] = d["learning_state"].replace("_", " ").title()
        d["predicted_p_correct"] = stark_engine.predict_correctness(d["mastery_prob"], bkt, 2.0) if is_assessed else None
        d["accuracy_pct"] = round((d["correct_count"] / attempts) * 100, 1) if is_assessed else None
        lst.append(d)
        by_id[int(d["concept_id"])] = d
    return lst, by_id


def _display_mastery(rows):
    return [{**m, "mastery_prob": m["demonstrated_mastery"]} for m in rows]


def _step_difficulty_up(diff: str) -> str:
    if diff == "easy":
        return "medium"
    if diff == "medium":
        return "hard"
    return "hard"


def _step_difficulty_down(diff: str) -> str:
    if diff == "hard":
        return "medium"
    if diff == "medium":
        return "easy"
    return "easy"


def _assessment_meta_dict(conn, assessment_row, concepts_by_id: Dict[int, Dict], mastery_by_id: Dict[int, Dict]) -> Dict:
    cur_cid = assessment_row["current_concept_id"]
    cur_cid_int = int(cur_cid) if cur_cid is not None else None
    cur_concept = concepts_by_id.get(cur_cid_int) if cur_cid_int else None
    cur_m = mastery_by_id.get(cur_cid_int) if cur_cid_int else None
    return {
        "id": int(assessment_row["id"]),
        "subject_id": assessment_row["subject_id"],
        "target_questions": int(assessment_row["target_questions"]),
        "answered_count": int(assessment_row["answered_count"]),
        "correct_count": int(assessment_row["correct_count"]),
        "avg_information_gain": round(float(assessment_row["avg_information_gain"] or 0.0), 4),
        "status": assessment_row["status"],
        "current_concept_id": cur_cid_int,
        "current_concept_name": cur_concept["name"] if cur_concept else None,
        "explicit_concept_id": int(assessment_row["explicit_concept_id"]) if assessment_row["explicit_concept_id"] is not None else None,
        "current_difficulty": str(assessment_row["current_difficulty"] or (cur_m["current_difficulty"] if cur_m else "easy")),
        "concept_sequence_count": int(assessment_row["concept_sequence_count"] or 0),
        "concept_correct_streak": int(assessment_row["concept_correct_streak"] or 0),
        "sequence_target": int(assessment_row["sequence_target"] or 6),
        "delivery_token": assessment_row["delivery_token"],
        "review_required": bool(cur_m and cur_m["remediation_active"] and not cur_m["remediation_reviewed"]),
        "in_remediation": bool(cur_m["remediation_active"]) if cur_m else bool(assessment_row["in_remediation"]),
        "remediation_progress": int(cur_m["remediation_progress"]) if cur_m else 0,
        "learning_state": cur_m["learning_state"] if cur_m else "not_assessed",
        "learning_state_label": cur_m["status_label"] if cur_m else "Not Assessed",
    }


def _load_misconception_lookup(conn) -> Dict[str, Dict]:
    rows = conn.execute("SELECT * FROM misconceptions").fetchall()
    return {r["code"]: dict(r) for r in rows}


def _load_user_detected_misconceptions(conn, user_id: int) -> List[Dict]:
    rows = conn.execute(
        """
        SELECT dm.*, m.code, m.title, m.category, m.description, m.why_it_happens,
               m.corrective_tip, m.severity_base, m.concept_id,
               c.name AS concept_name, s.name AS subject_name, s.accent_color,
               q.question_text, CASE WHEN sm.remediation_misconception_id=dm.misconception_id THEN COALESCE(sm.remediation_active,0) ELSE 0 END AS remediation_active,
               CASE WHEN sm.remediation_misconception_id=dm.misconception_id THEN COALESCE(sm.remediation_reviewed,0) ELSE 0 END AS remediation_reviewed,
               CASE WHEN sm.remediation_misconception_id=dm.misconception_id THEN COALESCE(sm.remediation_progress,0) ELSE 0 END AS remediation_progress
        FROM detected_misconceptions dm
        JOIN misconceptions m ON m.id = dm.misconception_id
        LEFT JOIN student_mastery sm ON sm.user_id=dm.user_id AND sm.concept_id=m.concept_id
        JOIN concepts c ON c.id = m.concept_id
        JOIN subjects s ON s.id = c.subject_id
        JOIN questions q ON q.id = dm.question_id
        WHERE dm.user_id = ?
        ORDER BY dm.resolved ASC, dm.occurrences DESC, dm.last_detected_at DESC
        """,
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def _get_recent_global_counts(conn, user_id: int) -> Dict[int, int]:
    rows = conn.execute(
        "SELECT question_id, COUNT(*) AS cnt FROM responses WHERE user_id = ? GROUP BY question_id",
        (user_id,),
    ).fetchall()
    return {int(r["question_id"]): int(r["cnt"]) for r in rows}


def _get_session_answered(conn, assessment_id: int) -> Set[int]:
    rows = conn.execute(
        "SELECT question_id FROM responses WHERE assessment_id = ?",
        (assessment_id,),
    ).fetchall()
    return {int(r["question_id"]) for r in rows}


def _build_mastery_progression(conn, user_id: int) -> List[Dict]:
    """Chronological progression of demonstrated mastery across assessed concepts only."""
    rows = conn.execute(
        """
        SELECT r.id, r.created_at, r.is_correct, r.mastery_before, r.mastery_after,
               r.uncertainty_after, r.information_gain, r.concept_id,
               c.name AS concept_name, s.name AS subject_name
        FROM responses r
        JOIN concepts c ON c.id = r.concept_id
        JOIN subjects s ON s.id = c.subject_id
        WHERE r.user_id = ?
        ORDER BY r.created_at ASC, r.id ASC
        """,
        (user_id,),
    ).fetchall()

    # Do NOT fabricate an arbitrary ~36-38% baseline for unassessed students.
    if not rows:
        return []

    assessed_state: Dict[int, float] = {}
    timeline: List[Dict] = []
    for idx, r in enumerate(rows, start=1):
        cid = int(r["concept_id"])
        assessed_state[cid] = float(r["mastery_after"])
        avg_m = (sum(assessed_state.values()) / max(1, len(assessed_state))) * 100
        timeline.append({
            "step": idx,
            "label": f"Q{idx}",
            "date": r["created_at"][:10],
            "overall_mastery": round(avg_m, 1),
            "concept_mastery_after": round(float(r["mastery_after"]) * 100, 1),
            "concept_name": r["concept_name"],
            "subject_name": r["subject_name"],
            "is_correct": bool(r["is_correct"]),
            "information_gain": round(float(r["information_gain"]), 4),
        })

    if len(timeline) > 40:
        step = max(1, len(timeline) // 35)
        sampled = timeline[::step]
        if sampled[-1]["step"] != timeline[-1]["step"]:
            sampled.append(timeline[-1])
        return sampled
    return timeline


def _compute_subject_performance(mastery_rows: List[Dict], conn, user_id: int) -> List[Dict]:
    resp_stats = conn.execute(
        """
        SELECT q.subject_id, COUNT(*) AS total, SUM(r.is_correct) AS correct
        FROM responses r
        JOIN questions q ON q.id = r.question_id
        WHERE r.user_id = ?
        GROUP BY q.subject_id
        """,
        (user_id,),
    ).fetchall()
    resp_map = {int(r["subject_id"]): dict(r) for r in resp_stats}

    grouped: Dict[int, Dict] = {}
    for m in mastery_rows:
        sid = int(m["subject_id"])
        if sid not in grouped:
            grouped[sid] = {
                "subject_id": sid,
                "subject_name": m["subject_name"],
                "subject_code": m["subject_code"],
                "accent_color": m["accent_color"],
                "concept_count": 0,
                "assessed_mastery_values": [],
                "assessed_uncertainty_values": [],
                "assessed_readiness_values": [],
            }
        grouped[sid]["concept_count"] += 1
        if m.get("is_assessed"):
            grouped[sid]["assessed_mastery_values"].append(float(m["mastery_prob"]))
            grouped[sid]["assessed_uncertainty_values"].append(float(m["uncertainty"]))
            if m.get("predicted_p_correct") is not None:
                grouped[sid]["assessed_readiness_values"].append(float(m["predicted_p_correct"]))

    focus = {r["subject_id"]:r["concept_id"] for r in conn.execute(
        "SELECT subject_id,concept_id FROM student_subject_focus WHERE user_id=?", (user_id,))}
    out = []
    for sid, gdata in grouped.items():
        m_vals = gdata["assessed_mastery_values"]
        u_vals = gdata["assessed_uncertainty_values"]
        r_vals = gdata["assessed_readiness_values"]
        assessed_cnt = len(m_vals)
        is_assessed = assessed_cnt > 0
        avg_m = (sum(m_vals) / assessed_cnt) if is_assessed else None
        avg_u = (sum(u_vals) / assessed_cnt) if is_assessed else 1.0
        avg_r = (sum(r_vals) / len(r_vals)) if r_vals else None
        rs = resp_map.get(sid, {"total": 0, "correct": 0})
        total = int(rs["total"] or 0)
        correct = int(rs["correct"] or 0)
        out.append({
            "subject_id": sid,
            "subject_name": gdata["subject_name"],
            "subject_code": gdata["subject_code"],
            "accent_color": gdata["accent_color"],
            "concept_count": gdata["concept_count"],
            "resume_concept_id": focus.get(sid),
            "mastered_count": sum(m["learning_state"] == "mastered" for m in mastery_rows if m["subject_id"] == sid),
            "remediation_count": sum(bool(m["remediation_active"]) for m in mastery_rows if m["subject_id"] == sid),
            "assessed_count": assessed_cnt,
            "is_assessed": is_assessed,
            "status_label": "Not Assessed" if not is_assessed else stark_engine.classify_mastery(avg_m, assessed_cnt, False),
            "mastery_pct": round(avg_m * 100, 1) if avg_m is not None else None,
            "uncertainty_pct": round(avg_u * 100, 1),
            "readiness_pct": round(avg_r * 100, 1) if avg_r is not None else None,
            "attempts": total,
            "correct": correct,
            "accuracy_pct": round((correct / total) * 100, 1) if total > 0 else None,
        })
    return out


def _award_achievements(conn, user_id: int) -> List[Dict]:
    newly = []
    total_resp = conn.execute("SELECT COUNT(*) FROM responses WHERE user_id = ?", (user_id,)).fetchone()[0]
    mastered_cnt = conn.execute(
        "SELECT COUNT(*) FROM student_mastery WHERE user_id = ? AND learning_state = 'mastered' AND attempts_count > 0",
        (user_id,),
    ).fetchone()[0]
    misc_cnt = conn.execute(
        "SELECT COUNT(*) FROM detected_misconceptions WHERE user_id = ?",
        (user_id,),
    ).fetchone()[0]
    user = conn.execute("SELECT streak_days FROM users WHERE id = ?", (user_id,)).fetchone()

    candidates = []
    if total_resp >= 1:
        candidates.append(("FIRST_STEP", "Neural Link Active", "Submitted your first adaptive diagnostic response.", "blue"))
    if total_resp >= 10:
        candidates.append(("TEN_ANSWERED", "Momentum Builder", "Answered 10+ adaptive diagnostic questions.", "gold"))
    if mastered_cnt >= 3:
        candidates.append(("THREE_MASTERED", "Concept Vanguard", "Reached ≥80% BKT mastery in 3+ concepts.", "blue"))
    if misc_cnt >= 1:
        candidates.append(("ERROR_HUNTER", "Pattern Uncovered", "LOKI mapped a diagnostic misconception signature.", "violet"))
    if user and user["streak_days"] >= 5:
        candidates.append(("STREAK_5", "5-Day Neural Streak", "Sustained focused diagnostic practice for 5+ days.", "gold"))

    for code, title, desc, accent in candidates:
        exists = conn.execute(
            "SELECT 1 FROM achievements WHERE user_id = ? AND badge_code = ?",
            (user_id, code),
        ).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO achievements (user_id, badge_code, title, description, accent) VALUES (?, ?, ?, ?, ?)",
                (user_id, code, title, desc, accent),
            )
            newly.append({"badge_code": code, "title": title, "description": desc, "accent": accent})
    return newly


# All student-targeted reads and teacher aggregates use the roster.
def _requested_student_id():
    uid = int(g.current_user["id"])
    sid = request.args.get("student_id")
    if sid is None:
        return uid
    try:
        target=int(sid)
    except ValueError:
        raise BadRequest("Invalid student_id")
    if target == uid:
        return uid
    if g.current_user["role"] != "teacher":
        raise Forbidden("Not authorized for this student")
    conn=get_db()
    try:
        row=conn.execute("""SELECT 1 FROM teacher_roster tr JOIN users s ON s.id=tr.student_id
            WHERE tr.teacher_id=? AND tr.student_id=? AND s.role='student'
            AND (?=0 OR s.is_demo=1)""",(uid,target,g.current_user["is_demo"])).fetchone()
        if not row:
            raise Forbidden("Student not in your assigned roster")
        return target
    finally:
        conn.close()


@app.errorhandler(Forbidden)
@app.errorhandler(BadRequest)
def _access_error(error):
    return jsonify({"error":error.description}),error.code


def _teacher_scope(conn):
    # IDs originate in SQLite, not request input. Empty scope selects no students.
    ids=[str(int(r[0])) for r in conn.execute("""SELECT s.id FROM teacher_roster tr JOIN users s ON s.id=tr.student_id
        WHERE tr.teacher_id=? AND s.role='student' AND (?=0 OR s.is_demo=1)""",
        (g.current_user["id"],g.current_user["is_demo"]))]
    return "(" + ",".join(ids or ["NULL"]) + ")"


# ---------------- Auth Middleware ----------------

def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        token = auth_header.replace("Bearer ", "").strip() if auth_header.startswith("Bearer ") else ""
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        conn = get_db()
        try:
            row = conn.execute(
                """
                SELECT u.* FROM sessions_auth s
                JOIN users u ON u.id = s.user_id
                WHERE s.token = ?
                """,
                (token,),
            ).fetchone()
            if not row:
                return jsonify({"error": "Invalid or expired session token"}), 401
            g.current_user = row
            g.auth_token = token
        finally:
            conn.close()
        return fn(*args, **kwargs)
    return wrapper


def require_role(role: str):
    def decorator(fn):
        @wraps(fn)
        @require_auth
        def wrapper(*args, **kwargs):
            if g.current_user["role"] != role:
                return jsonify({"error": f"Requires {role} role"}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def _create_session_token(conn, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    conn.execute("INSERT INTO sessions_auth (token, user_id) VALUES (?, ?)", (token, user_id))
    return token


# ---------------- Health & Engine Metadata ----------------

@app.route("/api/health", methods=["GET"])
def health():
    conn = get_db()
    try:
        counts = {
            "students": conn.execute("SELECT COUNT(*) FROM users WHERE role='student'").fetchone()[0],
            "subjects": conn.execute("SELECT COUNT(*) FROM subjects").fetchone()[0],
            "concepts": conn.execute("SELECT COUNT(*) FROM concepts").fetchone()[0],
            "questions": conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0],
            "misconceptions": conn.execute("SELECT COUNT(*) FROM misconceptions").fetchone()[0],
            "responses": conn.execute("SELECT COUNT(*) FROM responses").fetchone()[0],
        }
    finally:
        conn.close()
    return jsonify({
        "status": "online",
        "brand": "TRINIVEX BY STARKTECH",
        "tagline": "Three Intelligences. One Learning Revolution.",
        "database_counts": counts,
        "engines": {
            "STARK": stark_engine.get_model_metadata(),
            "LOKI": {"engine": loki_engine.ENGINE_NAME, "model_type": loki_engine.MODEL_TYPE},
            "STRANGE": {"engine": strange_engine.ENGINE_NAME, "model_type": strange_engine.MODEL_TYPE},
        },
    })


@app.route("/api/diagnostics/benchmark", methods=["GET"])
@require_auth
def benchmark_results():
    return jsonify(validation_report)


@app.route("/api/subjects", methods=["GET"])
def get_subjects():
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT s.*,
                   (SELECT COUNT(*) FROM concepts c WHERE c.subject_id = s.id) AS concept_count,
                   (SELECT COUNT(*) FROM questions q WHERE q.subject_id = s.id) AS question_count
            FROM subjects s ORDER BY s.id
            """
        ).fetchall()
        return jsonify({"subjects": [dict(r) for r in rows]})
    finally:
        conn.close()


@app.route("/api/concepts", methods=["GET"])
@require_auth
def get_concepts():
    user_id = g.current_user["id"]
    conn = get_db()
    try:
        mastery_rows, _ = _load_mastery_rows(conn, user_id)
        return jsonify({"concepts": _display_mastery(mastery_rows),
                        "subject_progress": _compute_subject_performance(mastery_rows, conn, user_id)})
    finally:
        conn.close()


# ---------------- Auth Routes ----------------

@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json(force=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    role = str(data.get("role", "student")).lower()
    if role not in ("student", "teacher"):
        return jsonify({"error": "Invalid account role."}), 400
    if email.endswith("@trinivex.ai"):
        return jsonify({"error":"This domain is reserved for demo accounts."}),400

    if not name or not email or len(password) < 6:
        return jsonify({"error": "Name, valid email, and password (min 6 chars) are required."}), 400

    conn = get_db()
    try:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return jsonify({"error": "An account with this email already exists."}), 409

        cur = conn.execute(
            """INSERT INTO users
               (name, email, password_hash, role, avatar_initials, grade_level, learning_goal, onboarded, streak_days, xp_points)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                name, email, generate_password_hash(password), role, _initials(name),
                str(data.get("grade_level", "Undergraduate")),
                str(data.get("learning_goal", "Master Core STEM Concepts")),
                1 if role == "teacher" else 0,
                1 if role == "student" else 0,
                100 if role == "student" else 0,
            ),
        )
        uid = cur.lastrowid
        _ensure_student_mastery(conn, uid)
        token = _create_session_token(conn, uid)
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        conn.commit()
        return jsonify({"token": token, "user": _user_dict(user_row)}), 201
    finally:
        conn.close()


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json(force=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not row or not check_password_hash(row["password_hash"], password):
            return jsonify({"error": "Invalid email or password."}), 401
        _ensure_student_mastery(conn, row["id"])
        token = _create_session_token(conn, row["id"])
        conn.commit()
        return jsonify({"token": token, "user": _user_dict(row)})
    finally:
        conn.close()


@app.route("/api/auth/demo", methods=["POST"])
def demo_login():
    data = request.get_json(force=True) or {}
    role = str(data.get("role", "student")).lower()
    email = "dr.kavya@trinivex.ai" if role == "teacher" else "aarav.demo@trinivex.ai"

    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM users WHERE email = ? AND is_demo=1", (email,)).fetchone()
        if not row:
            return jsonify({"error": "Demo account missing; run seed_data.py."}), 404
        _ensure_student_mastery(conn, row["id"])
        token = _create_session_token(conn, row["id"])
        conn.commit()
        return jsonify({"token": token, "user": _user_dict(row)})
    finally:
        conn.close()


@app.route("/api/auth/onboard", methods=["POST"])
@require_auth
def onboard():
    data = request.get_json(force=True) or {}
    grade = str(data.get("grade_level", "Undergraduate")).strip() or "Undergraduate"
    goal = str(data.get("learning_goal", "Master Core STEM Concepts")).strip() or "Master Core STEM Concepts"
    pref = str(data.get("preferred_difficulty", "adaptive")).lower()
    if pref not in ("adaptive", "easy", "medium", "hard"):
        pref = "adaptive"

    conn = get_db()
    try:
        conn.execute(
            """UPDATE users
               SET grade_level = ?, learning_goal = ?, preferred_difficulty = ?, onboarded = 1
               WHERE id = ?""",
            (grade, goal, pref, g.current_user["id"]),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (g.current_user["id"],)).fetchone()
        conn.commit()
        return jsonify({"user": _user_dict(row)})
    finally:
        conn.close()


@app.route("/api/auth/me", methods=["GET"])
@require_auth
def me():
    return jsonify({"user": _user_dict(g.current_user)})


@app.route("/api/auth/logout", methods=["POST"])
@require_auth
def logout():
    conn = get_db()
    try:
        conn.execute("DELETE FROM sessions_auth WHERE token = ?", (g.auth_token,))
        conn.commit()
        return jsonify({"ok": True})
    finally:
        conn.close()


# ---------------- Student Dashboard ----------------

@app.route("/api/student/dashboard", methods=["GET"])
@require_auth
def student_dashboard():
    user_id = _requested_student_id()

    conn = get_db()
    try:
        mastery_rows, mastery_by_id = _load_mastery_rows(conn, user_id)
        stark_summary = stark_engine.summarize_profile(mastery_rows)
        subject_perf = _compute_subject_performance(mastery_rows, conn, user_id)
        detected_misc = _load_user_detected_misconceptions(conn, user_id)
        loki_fp = loki_engine.build_fingerprint(detected_misc)
        progression = _build_mastery_progression(conn, user_id)

        concepts, concepts_by_id = _load_concepts_by_id(conn)
        misc_counts_by_concept: Dict[int, int] = {}
        active_misc_concepts: Set[int] = set()
        for dm in detected_misc:
            if not dm.get("resolved", 0):
                cid = int(dm["concept_id"])
                misc_counts_by_concept[cid] = misc_counts_by_concept.get(cid, 0) + int(dm["occurrences"])
                active_misc_concepts.add(cid)

        roadmap = strange_engine.generate_roadmap(concepts, mastery_by_id, misc_counts_by_concept)

        recent_assessments = conn.execute(
            """
            SELECT a.*, CASE
              WHEN (SELECT COUNT(DISTINCT c.subject_id) FROM responses r JOIN concepts c ON c.id=r.concept_id WHERE r.assessment_id=a.id)>1
                THEN 'Multiple Subjects'
              ELSE COALESCE((SELECT MIN(rs.name) FROM responses r JOIN concepts c ON c.id=r.concept_id
                             JOIN subjects rs ON rs.id=c.subject_id WHERE r.assessment_id=a.id),s.name)
              END AS subject_name
            FROM assessments a
            LEFT JOIN subjects s ON s.id = a.subject_id
            WHERE a.user_id = ?
            ORDER BY a.started_at DESC
            LIMIT 6
            """,
            (user_id,),
        ).fetchall()

        achievements = conn.execute(
            "SELECT * FROM achievements WHERE user_id = ? ORDER BY earned_at DESC",
            (user_id,),
        ).fetchall()

        resp_agg = conn.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(is_correct), 0) AS correct FROM responses WHERE user_id = ?",
            (user_id,),
        ).fetchone()

        # Preview next best question from STRANGE (respecting active remediation lock)
        questions = _load_questions(conn,user_id)
        recent_global = _get_recent_global_counts(conn, user_id)
        remediation_concepts = [m for m in mastery_rows if m.get("remediation_active")]
        active_sess = conn.execute("SELECT * FROM assessments WHERE user_id=? AND status='in_progress' ORDER BY id DESC LIMIT 1",(user_id,)).fetchone()
        preview_lock_cid = int(active_sess["current_concept_id"]) if active_sess and active_sess["current_concept_id"] else (int(remediation_concepts[0]["concept_id"]) if remediation_concepts else None)
        preview_rem_mode = bool(preview_lock_cid and mastery_by_id[preview_lock_cid]["remediation_active"])
        preview_target_diff = (
            "easy" if preview_rem_mode else (mastery_by_id[preview_lock_cid]["current_difficulty"] if preview_lock_cid else None)
        )
        next_q_rec = strange_engine.select_next_question(
            questions=questions,
            mastery_by_concept=mastery_by_id,
            concepts_by_id=concepts_by_id,
            active_misconception_concepts=active_misc_concepts,
            answered_in_session=set(),
            recently_answered_global=recent_global,
            locked_concept_id=preview_lock_cid,
            remediation_mode=preview_rem_mode,
            target_difficulty=preview_target_diff if preview_lock_cid else None,
        )

        if active_sess and active_sess["pending_selection_json"]:
            next_q_rec=json.loads(active_sess["pending_selection_json"])
        # Current active session info (if any)
        active_sess = conn.execute(
            "SELECT * FROM assessments WHERE user_id = ? AND status = 'in_progress' ORDER BY id DESC LIMIT 1",
            (user_id,),
        ).fetchone()
        active_topic = None
        if active_sess and active_sess["current_concept_id"]:
            ac_id = int(active_sess["current_concept_id"])
            ac_m = mastery_by_id.get(ac_id)
            if ac_m:
                active_topic = {
                    "concept_id": ac_id,
                    "concept_name": ac_m["concept_name"],
                    "subject_name": ac_m["subject_name"],
                    "current_difficulty": ac_m["current_difficulty"],
                    "learning_state": ac_m["learning_state"],
                    "status_label": ac_m["status_label"],
                    "remediation_active": ac_m["remediation_active"],
                    "remediation_progress": ac_m["remediation_progress"],
                    "assessment_id": int(active_sess["id"]),
                }
        elif remediation_concepts:
            rm = remediation_concepts[0]
            active_topic = {
                "concept_id": int(rm["concept_id"]),
                "concept_name": rm["concept_name"],
                "subject_name": rm["subject_name"],
                "current_difficulty": rm["current_difficulty"],
                "learning_state": rm["learning_state"],
                "status_label": rm["status_label"],
                "remediation_active": True,
                "remediation_progress": rm["remediation_progress"],
                "assessment_id": None,
            }
        target_user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        total_answered = int(resp_agg["total"])
        total_correct = int(resp_agg["correct"])
        overall_m = stark_summary["overall_mastery"]
        pred_r = stark_summary["predicted_readiness"]

        return jsonify({
            "user": _user_dict(target_user),
            "summary": {
                "is_assessed": bool(stark_summary["is_assessed"]),
                "assessed_concepts_count": int(stark_summary["assessed_count"]),
                "total_concepts_count": int(stark_summary["total_count"]),
                "state_counts": stark_summary["state_counts"],
                "overall_mastery_pct": round(float(overall_m) * 100, 1) if overall_m is not None else None,
                "average_uncertainty_pct": round(float(stark_summary["average_uncertainty"]) * 100, 1),
                "predicted_readiness_pct": round(float(pred_r) * 100, 1) if pred_r is not None else None,
                "total_answered": total_answered,
                "total_correct": total_correct,
                "accuracy_pct": round((total_correct / total_answered) * 100, 1) if total_answered > 0 else None,
                "active_misconceptions": int(loki_fp["active_unique"]),
                "recurring_misconceptions": int(loki_fp["recurring_count"]),
                "remediation_count": len(remediation_concepts),
                "streak_days": int(target_user["streak_days"]),
                "xp_points": int(target_user["xp_points"]),
            },
            "current_topic": active_topic,
            "remediation_concepts": [
                {
                    "concept_id": int(m["concept_id"]),
                    "concept_name": m["concept_name"],
                    "subject_name": m["subject_name"],
                    "current_difficulty": m["current_difficulty"],
                    "remediation_progress": m["remediation_progress"],
                    "demonstrated_mastery_pct": m["demonstrated_mastery_pct"],
                }
                for m in remediation_concepts
            ],
            "subject_performance": subject_perf,
            "concept_mastery": _display_mastery(mastery_rows),
            "progression": progression,
            "recent_assessments": [{k:v for k,v in dict(a).items() if k not in {"option_order_json","delivery_token","pending_selection_json","pending_question_id"}} for a in recent_assessments],
            "detected_misconceptions": detected_misc[:5],
            "recommended_activities": roadmap[:6],
            "next_best_question": next_q_rec,
            "achievements": [dict(b) for b in achievements],
        })
    finally:
        conn.close()


# ---------------- Adaptive Assessment Flow ----------------

def _build_concept_remediation_material(conn, concept: Dict, m_row: Dict, concepts_by_id: Dict[int, Dict], question_explanation: str = "", loki_res=None) -> Dict:
    prereq_code = concept.get("prerequisite_code")
    prereq_name = None
    if prereq_code:
        for c in concepts_by_id.values():
            if c.get("code") == prereq_code:
                prereq_name = c.get("name")
                break
    if loki_res is not None:
        return loki_engine.build_remediation_material(
            loki_result=loki_res,
            concept=concept,
            question_explanation=question_explanation,
            prerequisite_name=prereq_name,
            restart_difficulty=str(m_row.get("current_difficulty") or "easy"),
            target_correct_to_exit=2,
        )
    # Build the same worked example again after refresh or switching topics.
    if not question_explanation and m_row.get("remediation_question_id"):
        previous = conn.execute("SELECT explanation FROM questions WHERE id=?", (m_row["remediation_question_id"],)).fetchone()
        if previous:
            question_explanation = previous["explanation"]
    # Build remediation material from stored misconception when resuming a concept in remediation
    misc_id = m_row.get("remediation_misconception_id")
    misc = None
    if misc_id:
        misc = conn.execute("SELECT * FROM misconceptions WHERE id = ?", (misc_id,)).fetchone()
    if misc:
        title = misc["title"]
        category = misc["category"]
        why = misc["why_it_happens"]
        tip = misc["corrective_tip"]
        detected = True
    else:
        title = f"Foundational Review: {concept['name']}"
        category = "Concept Reinforcement"
        why = "A previous answer on this concept triggered remediation. Review the core rule below before retrying."
        tip = concept.get("description", "Review the foundational principles step by step.")
        detected = False
    occurrences = conn.execute("SELECT occurrences FROM detected_misconceptions WHERE user_id=? AND misconception_id=?", (m_row.get("user_id"), misc_id)).fetchone() if misc else None
    repeat_count = int(occurrences["occurrences"]) if occurrences else 0
    steps = [
        f"Core concept: {concept.get('description', '')}",
        f"Key corrective rule: {tip}",
        *([f"Worked example: {question_explanation}"] if question_explanation else []),
        "Complete 2 consecutive guided (easy) questions to exit remediation and resume progression.",
    ]
    if prereq_code and prereq_name:
        steps.insert(0, f"Prerequisite anchor ({prereq_name}): review this foundation if needed.")
    return {
        "concept_id": int(concept["id"]),
        "concept_name": concept["name"],
        "concept_description": concept.get("description", ""),
        "prerequisite_code": prereq_code,
        "prerequisite_name": prereq_name,
        "misconception_detected": detected,
        "misconception_id": int(misc["id"]) if misc else None,
        "misconception_code": misc["code"] if misc else None,
        "title": title,
        "category": category,
        "severity": "high" if detected else "medium",
        "is_recurring": repeat_count > 1,
        "why_it_happens": why,
        "corrective_tip": tip,
        "question_explanation": question_explanation,
        "foundational_steps": steps,
        "restart_difficulty": str(m_row.get("current_difficulty") or "easy"),
        "remediation_target_correct": 2,
        "recommended_question_ids": [],
    }


def _choose_question(conn, uid, assessment, cid=None, subject_id=None, last_id=None, exclude=None):
    mastery_rows, mastery = _load_mastery_rows(conn, uid)
    _, concepts = _load_concepts_by_id(conn)
    questions = _load_questions(conn,uid)
    active = {int(m["concept_id"]) for m in _load_user_detected_misconceptions(conn, uid) if not m["resolved"]}
    answered = _get_session_answered(conn, assessment["id"]) if assessment else set()
    recent = _get_recent_global_counts(conn, uid)
    kwargs = dict(questions=questions, mastery_by_concept=mastery, concepts_by_id=concepts,
        active_misconception_concepts=active, answered_in_session=answered,
        recently_answered_global=recent, subject_filter_id=subject_id, last_question_id=last_id,
        exclude_concept_ids=exclude)
    if cid is None:
        # Prioritize active remediation, then unfinished non-mastered concepts.
        candidates = [m for m in mastery_rows if (subject_id is None or m["subject_id"] == subject_id)
                      and m["concept_id"] not in (exclude or set())]
        pending = [m for m in candidates if m["remediation_active"]]
        if pending:
            cid = int(pending[0]["concept_id"])
        else:
            unfinished = [m for m in candidates if m["learning_state"] != "mastered"]
            if unfinished:
                allowed = {m["concept_id"] for m in unfinished}
                kwargs["questions"] = [q for q in questions if q["concept_id"] in allowed]
            first = strange_engine.select_next_question(**kwargs)
            if not first:
                return None
            cid = int(first["selected"]["concept_id"])
    m = mastery.get(cid)
    if not m or (subject_id is not None and m["subject_id"] != subject_id):
        return None
    difficulty = "easy" if m["remediation_active"] or not m["is_assessed"] else m["current_difficulty"]
    # A paused question went through eligibility and ranking when delivered.
    # Restore it only if it still satisfies the current topic/tier requirements.
    pending = conn.execute("""SELECT p.selection_json,p.question_id FROM student_topic_pending p
        JOIN questions q ON q.id=p.question_id
        WHERE p.user_id=? AND p.concept_id=? AND q.concept_id=? AND q.difficulty=?""",
        (uid,cid,cid,difficulty)).fetchone()
    if pending and pending["question_id"] != last_id:
        try:
            saved = json.loads(pending["selection_json"])
            if saved["selected"]["question_id"] == pending["question_id"] and saved["selected"]["concept_id"] == cid:
                return saved
        except (ValueError, TypeError, KeyError):
            pass
    if m["remediation_active"]:
        cycle=int(m.get("remediation_cycle_after_id",0))
        practiced={int(r[0]) for r in conn.execute("""SELECT question_id FROM responses
            WHERE user_id=? AND concept_id=? AND id>? AND is_correct=1""",(uid,cid,cycle))}
        if m.get("remediation_question_id"):
            practiced.add(int(m["remediation_question_id"]))
        if last_id is not None:
            practiced.add(last_id)
        fresh=[q for q in questions if q["concept_id"]==cid and q["difficulty"]=="easy" and q["id"] not in practiced]
        if fresh:
            # Within the mandatory recovery tier, prefer a distinct transfer item
            # that contains the specific misconception as a distractor.
            misc=conn.execute("SELECT code FROM misconceptions WHERE id=?",(m.get("remediation_misconception_id"),)).fetchone()
            targeted=[q for q in fresh if misc and misc["code"] in q["distractor_map"].values()]
            questions=targeted or fresh
    kwargs.update(questions=questions, locked_concept_id=cid,
        remediation_mode=bool(m["remediation_active"]),
        target_difficulty="easy" if m["remediation_active"] or not m["is_assessed"] else m["current_difficulty"])
    return strange_engine.select_next_question(**kwargs)


def _save_delivery(conn, assessment_id, uid, selection, explicit=None):
    selected = selection["selected"]
    cid = int(selected["concept_id"])
    m = conn.execute("SELECT * FROM student_mastery WHERE user_id=? AND concept_id=?", (uid,cid)).fetchone()
    saved=conn.execute("SELECT option_order_json FROM student_topic_pending WHERE user_id=? AND concept_id=? AND question_id=?",
                       (uid,cid,selected["question_id"])).fetchone()
    order=_parse_order(saved["option_order_json"]) if saved else None
    order_json=json.dumps(order or _new_order())
    conn.execute("""INSERT INTO student_topic_pending(user_id,concept_id,question_id,selection_json,option_order_json)
        VALUES(?,?,?,?,?) ON CONFLICT(user_id,concept_id) DO UPDATE SET
        question_id=excluded.question_id,selection_json=excluded.selection_json,option_order_json=excluded.option_order_json""",
        (uid,cid,selected["question_id"],json.dumps(selection),order_json))
    conn.execute("""INSERT INTO student_subject_focus(user_id,subject_id,concept_id)
        SELECT ?,subject_id,id FROM concepts WHERE id=?
        ON CONFLICT(user_id,subject_id) DO UPDATE SET concept_id=excluded.concept_id""",(uid,cid))
    conn.execute("""UPDATE assessments SET current_concept_id=?, explicit_concept_id=?,
        current_difficulty=?, concept_sequence_count=?, concept_correct_streak=?,
        in_remediation=?, pending_question_id=?, pending_selection_json=?, option_order_json=?, delivery_token=?
        WHERE id=?""", (cid, explicit, selected["difficulty"], m["sequence_count"], m["consecutive_correct"],
        m["remediation_active"], selected["question_id"], json.dumps(selection), order_json, secrets.token_urlsafe(18), assessment_id))


def _delivery_payload(conn, assessment):
    uid = assessment["user_id"]
    _, mastery = _load_mastery_rows(conn, uid)
    _, concepts = _load_concepts_by_id(conn)
    current = assessment["current_concept_id"]
    qid = assessment["pending_question_id"]
    if not qid:
        return {"assessment": _assessment_meta_dict(conn, assessment, concepts, mastery), "question": None,
                "strange_decision": None, "remediation_material": None}
    q = next(q for q in _load_questions(conn) if q["id"] == qid)
    pub = _public_question(q,_parse_order(assessment["option_order_json"]))
    m = mastery[current]
    material = None
    if m["remediation_active"] and not m["remediation_reviewed"]:
        material = _build_concept_remediation_material(conn, concepts[current], m, concepts)
        # Do not reveal the practice question until the learner confirms review.
        pub["question_text"] = ""
        pub["options"] = {}
    return {"assessment": _assessment_meta_dict(conn, assessment, concepts, mastery),
        "question": pub, "strange_decision": json.loads(assessment["pending_selection_json"]),
        "remediation_material": material}


def _resume_assessment(conn, assessment):
    if not assessment["pending_question_id"]:
        # Backwards-compatible resume of legacy in-progress sessions.
        uid = assessment["user_id"]
        cid = assessment["current_concept_id"]
        last = conn.execute("SELECT concept_id,question_id FROM responses WHERE assessment_id=? ORDER BY id DESC LIMIT 1", (assessment["id"],)).fetchone()
        cid = cid or (last["concept_id"] if last else None)
        selection = _choose_question(conn,uid,assessment,cid,assessment["subject_id"],last["question_id"] if last else None)
        if not selection:
            return None
        _save_delivery(conn, assessment["id"], uid, selection, assessment["explicit_concept_id"])
        assessment = conn.execute("SELECT * FROM assessments WHERE id=?", (assessment["id"],)).fetchone()
    elif not _parse_order(assessment["option_order_json"]):
        _save_delivery(conn,assessment["id"],assessment["user_id"],
                       json.loads(assessment["pending_selection_json"]),assessment["explicit_concept_id"])
        assessment=conn.execute("SELECT * FROM assessments WHERE id=?",(assessment["id"],)).fetchone()
    return _delivery_payload(conn,assessment)


@app.route("/api/assessment/active", methods=["GET"])
@require_auth
def active_assessment():
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM assessments WHERE user_id=? AND status='in_progress' ORDER BY id DESC LIMIT 1", (g.current_user["id"],)).fetchone()
        result = _resume_assessment(conn,row) if row else None
        conn.commit()
        return jsonify(result or {"assessment": None})
    finally:
        conn.close()


def _subject_resume_topic(conn, uid, sid, last=None):
    """Resume the subject's unfinished bookmarked topic before adaptive ranking."""
    if sid is not None:
        row = conn.execute("""SELECT sm.* FROM student_subject_focus f JOIN student_mastery sm
            ON sm.user_id=f.user_id AND sm.concept_id=f.concept_id
            WHERE f.user_id=? AND f.subject_id=?""", (uid,sid)).fetchone()
    elif last and last["current_concept_id"]:
        row = conn.execute("SELECT * FROM student_mastery WHERE user_id=? AND concept_id=?",
                           (uid,last["current_concept_id"])).fetchone()
    else:
        row = None
    if row and (row["remediation_active"] or
                (row["learning_state"] != "mastered" and row["sequence_count"] < 6)):
        return row["concept_id"]
    return None


@app.route("/api/assessment/start", methods=["POST"])
@require_auth
def start_assessment():
    uid = g.current_user["id"]
    data = request.get_json(silent=True) or {}
    if g.current_user["role"] == "teacher" and data.get("educator_practice") is not True:
        return jsonify({"error": "Use educator practice mode to start your own assessment."}), 403
    try:
        sid = int(data["subject_id"]) if data.get("subject_id") not in (None,"","all") else None
        cid = int(data["concept_id"]) if data.get("concept_id") not in (None,"") else None
        count = max(3,min(15,int(data.get("target_questions",8))))
        detection_id=int(data["detection_id"]) if data.get("detection_id") is not None else None
    except (ValueError, TypeError):
        return jsonify({"error":"Invalid assessment configuration."}),400
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure_student_mastery(conn,uid)
        if detection_id is not None:
            target=conn.execute("""SELECT dm.misconception_id,dm.question_id,c.id concept_id,c.subject_id
                FROM detected_misconceptions dm JOIN misconceptions m ON m.id=dm.misconception_id
                JOIN concepts c ON c.id=m.concept_id WHERE dm.id=? AND dm.user_id=? AND dm.resolved=0""",
                (detection_id,uid)).fetchone()
            if not target or (cid is not None and cid!=target["concept_id"]) or (sid is not None and sid!=target["subject_id"]):
                return jsonify({"error":"Unresolved misconception not found for selected topic."}),404
            cid,sid=target["concept_id"],target["subject_id"]
            current=conn.execute("SELECT * FROM student_mastery WHERE user_id=? AND concept_id=?",(uid,cid)).fetchone()
            if not (current["remediation_active"] and current["remediation_misconception_id"]==target["misconception_id"]):
                cycle=conn.execute("SELECT COALESCE(MAX(id),0) FROM responses WHERE user_id=? AND concept_id=?",(uid,cid)).fetchone()[0]
                conn.execute("""UPDATE student_mastery SET remediation_active=1,remediation_reviewed=0,
                    remediation_progress=0,learning_state='remediation',current_difficulty='easy',
                    consecutive_correct=0,sequence_count=0,remediation_misconception_id=?,
                    remediation_question_id=?,remediation_cycle_after_id=? WHERE user_id=? AND concept_id=?""",
                    (target["misconception_id"],target["question_id"],cycle,uid,cid))
                conn.execute("DELETE FROM student_topic_pending WHERE user_id=? AND concept_id=?",(uid,cid))
                conn.execute("""UPDATE assessments SET pending_question_id=NULL,pending_selection_json=NULL,
                    delivery_token=NULL,option_order_json=NULL WHERE user_id=? AND current_concept_id=? AND status='in_progress'""",(uid,cid))
        if sid is not None and not conn.execute("SELECT 1 FROM subjects WHERE id=?", (sid,)).fetchone():
            return jsonify({"error":"Subject not found."}),404
        if cid is not None:
            concept = conn.execute("SELECT * FROM concepts WHERE id=?", (cid,)).fetchone()
            if not concept or (sid is not None and concept["subject_id"]!=sid):
                return jsonify({"error":"Concept not in selected subject."}),404
        if cid is not None:
            sid = concept["subject_id"]
        active = conn.execute("SELECT * FROM assessments WHERE user_id=? AND status='in_progress' ORDER BY id DESC LIMIT 1",(uid,)).fetchone()
        if active:
            # Omitted scope means resume, whereas a supplied subject (including
            # All Subjects) or topic is an explicit learner-selected plan.
            if cid is None and "subject_id" not in data:
                result = _resume_assessment(conn,active)
            elif sid == active["subject_id"] and cid == active["explicit_concept_id"]:
                result = _resume_assessment(conn,active)
            else:
                lock = cid if cid is not None else _subject_resume_topic(conn,uid,sid,active)
                # An explicit move changes future eligibility as well as
                # current delivery. The old topic's pending question stays saved.
                selection = _choose_question(conn,uid,active,lock,sid)
                if not selection:
                    return jsonify({"error":"No eligible questions for selected plan."}),404
                conn.execute("UPDATE assessments SET subject_id=?,concept_history_json='[]' WHERE id=?",
                             (sid,active["id"]))
                _save_delivery(conn,active["id"],uid,selection,cid)
                active = conn.execute("SELECT * FROM assessments WHERE id=?", (active["id"],)).fetchone()
                result = _delivery_payload(conn,active)
            conn.commit()
            return jsonify(result),200
        last = conn.execute("SELECT * FROM assessments WHERE user_id=? ORDER BY id DESC LIMIT 1",(uid,)).fetchone()
        lock = cid if cid is not None else _subject_resume_topic(conn,uid,sid,last)
        selection = _choose_question(conn,uid,None,lock,sid)
        if not selection:
            return jsonify({"error":"No matching questions available."}),404
        aid=conn.execute("INSERT INTO assessments(user_id,subject_id,target_questions,sequence_target) VALUES(?,?,?,6)",(uid,sid,count)).lastrowid
        _save_delivery(conn,aid,uid,selection,cid)
        row=conn.execute("SELECT * FROM assessments WHERE id=?",(aid,)).fetchone()
        result=_delivery_payload(conn,row)
        conn.commit()
        return jsonify(result),201
    finally:
        conn.close()


@app.route("/api/assessment/<int:assessment_id>/switch-concept", methods=["POST"])
@require_auth
def switch_assessment_concept(assessment_id):
    uid=g.current_user["id"]
    try:
        cid=int((request.get_json(silent=True) or {}).get("concept_id"))
    except (ValueError,TypeError):
        return jsonify({"error":"Valid concept_id required."}),400
    conn=get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT * FROM assessments WHERE id=? AND user_id=?", (assessment_id,uid)).fetchone()
        if not row:
            return jsonify({"error":"Assessment not found."}),404
        if row["status"]!="in_progress":
            return jsonify({"error":"Assessment completed."}),409
        target=conn.execute("SELECT subject_id FROM concepts WHERE id=?",(cid,)).fetchone()
        if not target:
            return jsonify({"error":"Concept not found."}),404
        prev=row["current_concept_id"]
        if prev!=cid or not row["pending_question_id"] or row["explicit_concept_id"]!=cid or row["subject_id"]!=target["subject_id"]:
            selection=_choose_question(conn,uid,row,cid,target["subject_id"])
            if not selection:
                return jsonify({"error":"No eligible questions."}),404
            conn.execute("UPDATE assessments SET subject_id=?,concept_history_json='[]' WHERE id=?",(target["subject_id"],assessment_id))
            _save_delivery(conn,assessment_id,uid,selection,cid)
            row=conn.execute("SELECT * FROM assessments WHERE id=?",(assessment_id,)).fetchone()
        result=_delivery_payload(conn,row)
        result.update(switched_from_concept_id=prev,preserved_previous_state=True)
        conn.commit()
        return jsonify(result)
    finally:
        conn.close()


@app.route("/api/assessment/<int:assessment_id>/review", methods=["POST"])
@require_auth
def acknowledge_review(assessment_id):
    uid=g.current_user["id"]
    data=request.get_json(silent=True) or {}
    conn=get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT * FROM assessments WHERE id=? AND user_id=?",(assessment_id,uid)).fetchone()
        if not row:
            return jsonify({"error":"Assessment not found."}),404
        if row["status"]!="in_progress" or data.get("delivery_token")!=row["delivery_token"] or not row["delivery_token"] or not _parse_order(row["option_order_json"]):
            return jsonify({"error":"Review is no longer current. Resume your session."}),409
        m=conn.execute("SELECT remediation_active FROM student_mastery WHERE user_id=? AND concept_id=?",(uid,row["current_concept_id"])).fetchone()
        if not m or not m["remediation_active"] or data.get("reviewed") is not True:
            return jsonify({"error":"Confirm the foundational review first."}),400
        conn.execute("UPDATE student_mastery SET remediation_reviewed=1 WHERE user_id=? AND concept_id=?",(uid,row["current_concept_id"]))
        result=_delivery_payload(conn,row)
        conn.commit()
        return jsonify(result)
    finally:
        conn.close()


@app.route("/api/assessment/answer", methods=["POST"])
@require_auth
def submit_answer():
    user_id = g.current_user["id"]
    data = request.get_json(force=True) or {}

    try:
        assessment_id = int(data.get("assessment_id", 0))
        question_id = int(data.get("question_id", 0))
    except (ValueError, TypeError):
        return jsonify({"error":"Invalid assessment or question ID."}), 400
    selected_option = str(data.get("selected_option", "")).strip().upper()
    try:
        response_time_sec = max(0.0,min(86400.0,float(data.get("response_time_sec", 15.0))))
    except (ValueError,TypeError):
        return jsonify({"error":"Invalid response time."}),400
    if not assessment_id or not question_id or selected_option not in ("A", "B", "C", "D"):
        return jsonify({"error": "Valid assessment_id, question_id, and selected_option (A-D) required."}), 400

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        assessment = conn.execute("SELECT * FROM assessments WHERE id=? AND user_id=?", (assessment_id,user_id)).fetchone()
        if not assessment:
            return jsonify({"error":"Assessment session not found."}),404
        if assessment["status"] != "in_progress" or assessment["pending_question_id"] != question_id or not assessment["delivery_token"] or data.get("delivery_token") != assessment["delivery_token"]:
            return jsonify({"error":"Question already answered or no longer current. Resume your session."}),409
        gate = conn.execute("SELECT remediation_active,remediation_reviewed FROM student_mastery WHERE user_id=? AND concept_id=?", (user_id,assessment["current_concept_id"])).fetchone()
        if gate and gate["remediation_active"] and not gate["remediation_reviewed"]:
            return jsonify({"error":"Review and acknowledge the foundational material before submitting an answer."}),409

        questions = _load_questions(conn,user_id)
        q_map = {int(q["id"]): q for q in questions}
        if question_id not in q_map:
            return jsonify({"error": "Question not found."}), 404

        q = q_map[question_id]
        cid = int(q["concept_id"])
        # Consumed deliveries cannot be restored; this deletion and the
        # response/mastery/next delivery commit atomically.
        conn.execute("DELETE FROM student_topic_pending WHERE user_id=? AND concept_id=?",(user_id,cid))
        order=_parse_order(assessment["option_order_json"])
        if not order:
            return jsonify({"error":"Resume this assessment to receive the updated answer order."}),409
        display_selected=selected_option
        display_correct="ABCD"[order.index(q["correct_option"])]
        selected_option=order["ABCD".index(display_selected)]
        is_correct = selected_option == str(q["correct_option"]).upper()

        _, concepts_by_id = _load_concepts_by_id(conn)
        concept = concepts_by_id[cid]
        _, mastery_by_id = _load_mastery_rows(conn, user_id)
        m_row = mastery_by_id[cid]
        m_before = float(m_row["mastery_prob"]) if m_row["is_assessed"] else float(concept["bkt_p_l0"])
        attempts_before = int(m_row["attempts_count"])
        correct_before = int(m_row["correct_count"])
        diff_before = str(q["difficulty"])
        prev_consec_correct = int(m_row.get("consecutive_correct", 0))
        prev_consec_wrong = int(m_row.get("consecutive_wrong", 0))
        rem_active_before = bool(m_row.get("remediation_active", False))
        prev_rem_prog = int(m_row.get("remediation_progress", 0))

        delivered_score=json.loads(assessment["pending_selection_json"])["selected"]
        bkt = BKTParams(
            p_l0=float(concept["bkt_p_l0"]),
            p_t=float(concept["bkt_p_t"]),
            p_g=float(delivered_score.get("item_base_p_g",concept["bkt_p_g"])),
            p_s=float(delivered_score.get("item_base_p_s",concept["bkt_p_s"])),
        )

        # ---- STEP 1: STARK updates student mastery estimate (for THIS concept only) ----
        stark_res = stark_engine.update_mastery(
            concept_id=cid,
            concept_name=concept["name"],
            mastery_before=m_before,
            attempts_count=attempts_before,
            is_correct=is_correct,
            difficulty_value=float(q["difficulty_value"]),
            bkt_params=bkt,
        )

        # ---- STEP 2: LOKI checks distractor for misconception ----
        misc_lookup = _load_misconception_lookup(conn)
        existing_miscs = _load_user_detected_misconceptions(conn, user_id)
        prior_by_code = {m["code"]: int(m["occurrences"]) for m in existing_miscs}
        concept_questions = [item for item in questions if int(item["concept_id"]) == cid]

        loki_res = loki_engine.analyze_response(
            is_correct=is_correct,
            selected_option=display_selected,
            correct_option=display_correct,
            distractor_map={label:q["distractor_map"][canonical] for label,canonical in zip("ABCD",order) if canonical in q["distractor_map"]},
            misconception_lookup=misc_lookup,
            prior_occurrences_by_code=prior_by_code,
            concept_questions=concept_questions,
            current_question_id=question_id,
        )

        now_iso = datetime.now(timezone.utc).replace(tzinfo=None).isoformat(sep=" ", timespec="seconds")

        # ---- Adaptive Difficulty & Remediation State Transition (strictly within cid!) ----
        new_rem_active = rem_active_before
        new_rem_prog = prev_rem_prog
        new_rem_misc_id = m_row.get("remediation_misconception_id")
        cycle_after=int(m_row.get("remediation_cycle_after_id",0))
        new_diff = diff_before
        new_consec_correct = prev_consec_correct
        new_consec_wrong = prev_consec_wrong
        remediation_triggered = False
        remediation_exited = False
        remediation_material = None
        diff_reason = ""

        seq_count_before = int(m_row["sequence_count"])
        seq_target = int(assessment["sequence_target"] or 6)
        history = json.loads(assessment["concept_history_json"] or "[]")

        if is_correct:
            new_consec_correct = prev_consec_correct + 1
            new_consec_wrong = 0
            new_seq_count = min(seq_target, seq_count_before + 1)
            new_seq_streak = prev_consec_correct + 1

            if rem_active_before:
                new_rem_prog = prev_rem_prog + 1
                if new_rem_prog >= 2:
                    # Student demonstrated understanding -> exit remediation & gently advance
                    new_rem_active = False
                    new_rem_prog = 0
                    new_rem_misc_id = None
                    remediation_exited = True
                    new_diff = "medium"
                    new_consec_correct = 0
                    diff_reason = (
                        f"Demonstrated understanding (2/2 correct in remediation) on {concept['name']}; "
                        f"exiting remediation and advancing difficulty from {diff_before} to {new_diff}."
                    )
                    # Recovery is evidence for the currently targeted misconception,
                    # not a blanket resolution of every misconception in this topic.
                    if m_row.get("remediation_misconception_id"):
                        mid=m_row["remediation_misconception_id"]
                        code=conn.execute("SELECT code FROM misconceptions WHERE id=?",(mid,)).fetchone()["code"]
                        evidence={question_id}
                        evidence.update(r[0] for r in conn.execute("""SELECT question_id FROM responses
                            WHERE user_id=? AND concept_id=? AND id>? AND is_correct=1""",(user_id,cid,cycle_after)))
                        evidence.discard(m_row.get("remediation_question_id"))
                        targeted=any(code in q_map[e]["distractor_map"].values() for e in evidence if e in q_map)
                        if len(evidence)>=2 and targeted:
                            conn.execute("UPDATE detected_misconceptions SET resolved=1 WHERE user_id=? AND misconception_id=?",(user_id,mid))
                            diff_reason += " Targeted review supported by two distinct recovery items."
                        else:
                            diff_reason += " Targeted evidence remains insufficient; the misconception stays open in LOKI."
                else:
                    new_rem_active = True
                    new_diff = "easy"
                    diff_reason = (
                        f"Good progress in remediation ({new_rem_prog}/2 correct) on {concept['name']}; "
                        "staying at easy difficulty for one more guided confirmation question."
                    )
            else:
                # Gradual progression strictly within the same concept
                if diff_before == "easy" and new_consec_correct >= 2:
                    new_diff = "medium"
                    diff_reason = (
                        f"{new_consec_correct} consecutive correct answers on {concept['name']}; "
                        "gradually increasing difficulty from easy to medium."
                    )
                    new_consec_correct = 0  # Require fresh streak for next tier
                elif diff_before == "medium" and new_consec_correct >= 2:
                    new_diff = "hard"
                    diff_reason = (
                        f"Strong sustained performance ({stark_res.mastery_after*100:.1f}% mastery, "
                        f"{new_consec_correct} consecutive correct) on {concept['name']}; "
                        "advancing difficulty from medium to hard."
                    )
                    new_consec_correct = 0
                else:
                    diff_reason = (
                        f"Maintaining '{diff_before}' difficulty on {concept['name']} "
                        "until sustained performance supports stepping up."
                    )
        else:
            # WRONG ANSWER -> LOKI triggers remediation for THIS concept ONLY
            new_consec_correct = 0
            new_consec_wrong = prev_consec_wrong + 1
            new_rem_active = True
            new_rem_prog = 0
            new_rem_misc_id = loki_res.misconception_id
            cycle_after=conn.execute("SELECT COALESCE(MAX(id),0) FROM responses WHERE user_id=? AND concept_id=?",(user_id,cid)).fetchone()[0]
            remediation_triggered = True
            new_seq_count = 0  # Restart concept learning sequence with easier questions
            new_seq_streak = 0

            # Lower difficulty smoothly within the same concept
            new_diff = "easy"
            if diff_before == "easy":
                diff_reason = (
                    f"Incorrect response triggered remediation on {concept['name']}; "
                    "restarting sequence at easy foundational difficulty."
                )
            else:
                diff_reason = (
                    f"Incorrect response triggered remediation on {concept['name']}; "
                    f"lowering difficulty from {diff_before} to {new_diff} for guided recovery."
                )

            # Build structured foundational remediation material BEFORE next question
            remediation_material = _build_concept_remediation_material(
                conn,
                concept,
                {**m_row, "current_difficulty": new_diff, "remediation_misconception_id": new_rem_misc_id},
                concepts_by_id,
                question_explanation=q["explanation"],
                loki_res=loki_res,
            )

        hard_correct = int(m_row["hard_correct_count"]) + int(is_correct and q["difficulty"]=="hard")
        reviewed = int(m_row["remediation_reviewed"]) if new_rem_active and is_correct else 0
        last_wrong = question_id if not is_correct else m_row.get("remediation_question_id")
        new_state_key = stark_engine.learning_state_key(stark_res.mastery_after, attempts_before + 1, new_rem_active)
        if new_state_key == "mastered" and not (hard_correct >= 1 and new_diff=="hard" or m_row["learning_state"]=="mastered"):
            new_state_key = "developing"
        new_state_label = new_state_key.replace("_"," ").title()
        stark_res.status_label = new_state_label

        # Update DB: ONLY this concept's student_mastery row is modified!
        conn.execute(
            """UPDATE student_mastery
               SET mastery_prob = ?, uncertainty = ?, attempts_count = ?, correct_count = ?,
                   is_assessed = 1, learning_state = ?, current_difficulty = ?,
                   consecutive_correct = ?, consecutive_wrong = ?,
                   remediation_active = ?, remediation_progress = ?,
                   remediation_misconception_id = ?, remediation_reviewed=?, sequence_count=?, hard_correct_count=?, remediation_question_id=?, remediation_cycle_after_id=?, last_updated = ?
               WHERE user_id = ? AND concept_id = ?""",
            (
                stark_res.mastery_after, stark_res.uncertainty_after,
                attempts_before + 1, correct_before + (1 if is_correct else 0),
                new_state_key, new_diff,
                new_consec_correct, new_consec_wrong,
                1 if new_rem_active else 0, new_rem_prog,
                new_rem_misc_id, reviewed, new_seq_count, hard_correct, last_wrong, cycle_after, now_iso, user_id, cid,
            ),
        )
        conn.execute(
            """INSERT INTO mastery_history (user_id, concept_id, mastery_prob, uncertainty, event_type, recorded_at)
               VALUES (?, ?, ?, ?, 'response', ?)""",
            (user_id, cid, stark_res.mastery_after, stark_res.uncertainty_after, now_iso),
        )

        # Persist LOKI detection
        if loki_res.misconception_detected and loki_res.misconception_id:
            existing_dm = conn.execute(
                "SELECT id FROM detected_misconceptions WHERE user_id = ? AND misconception_id = ?",
                (user_id, loki_res.misconception_id),
            ).fetchone()
            if existing_dm:
                conn.execute(
                    """UPDATE detected_misconceptions
                       SET occurrences = occurrences + 1, resolved = 0, question_id = ?, assessment_id = ?, last_detected_at = ?
                       WHERE id = ?""",
                    (question_id, assessment_id, now_iso, existing_dm["id"]),
                )
            else:
                conn.execute(
                    """INSERT INTO detected_misconceptions
                       (user_id, misconception_id, question_id, assessment_id, occurrences, resolved, last_detected_at)
                       VALUES (?, ?, ?, ?, 1, 0, ?)""",
                    (user_id, loki_res.misconception_id, question_id, assessment_id, now_iso),
                )

        # Update in-memory mastery map so STRANGE immediately sees STARK's + remediation update!
        mastery_by_id[cid] = {
            **m_row,
            "mastery_prob": stark_res.mastery_after,
            "demonstrated_mastery": round(stark_res.mastery_after, 4),
            "demonstrated_mastery_pct": round(stark_res.mastery_after * 100, 1),
            "uncertainty": stark_res.uncertainty_after,
            "attempts_count": attempts_before + 1,
            "correct_count": correct_before + (1 if is_correct else 0),
            "is_assessed": True,
            "learning_state": new_state_key,
            "status_label": new_state_label,
            "current_difficulty": new_diff,
            "consecutive_correct": new_consec_correct,
            "consecutive_wrong": new_consec_wrong,
            "remediation_active": new_rem_active,
            "remediation_progress": new_rem_prog,
            "remediation_misconception_id": new_rem_misc_id,
            "remediation_reviewed": reviewed,
            "sequence_count": new_seq_count,
            "hard_correct_count": hard_correct,
            "remediation_question_id": last_wrong,
        }

        updated_miscs = _load_user_detected_misconceptions(conn, user_id)
        active_misc_concepts = {int(m["concept_id"]) for m in updated_miscs if not m.get("resolved", 0)}

        answered_in_session = _get_session_answered(conn, assessment_id)
        answered_in_session.add(question_id)
        recent_global = _get_recent_global_counts(conn, user_id)
        recent_global[question_id] = recent_global.get(question_id, 0) + 1

        # Compute EIG of answered question using prior mastery
        eig_info = strange_engine.expected_information_gain(m_before, bkt, float(q["difficulty_value"]))
        answered_eig = eig_info["eig"]

        # ---- STEP 3: STRANGE selects the NEXT best question (topic-continuity & remediation FIRST!) ----
        new_answered = int(assessment["answered_count"]) + 1
        new_correct = int(assessment["correct_count"]) + (1 if is_correct else 0)
        # Session length is a minimum during mandatory remediation; do not
        # let the final wrong response bypass the recovery gate.
        sequence_complete = not new_rem_active and (new_state_key == "mastered" or new_seq_count >= seq_target)
        is_completed = new_answered >= int(assessment["target_questions"]) and sequence_complete
        explicit_cid = assessment["explicit_concept_id"]
        next_concept_id = cid
        next_rem_mode = new_rem_active
        next_target_diff = new_diff
        next_seq_count = new_seq_count
        next_seq_streak = new_consec_correct
        topic_transition_reason = f"Continuing {concept['name']} ({new_seq_count}/{seq_target})."
        topic_changed = False
        next_selection = None
        next_question_pub = None
        if not is_completed:
            if sequence_complete and explicit_cid is None:
                history = list(dict.fromkeys(history + [cid]))
                # Only after completion can the auto mode choose another topic.
                next_selection = _choose_question(conn,user_id,assessment,subject_id=assessment["subject_id"],last_id=question_id,exclude=set(history))
                if next_selection:
                    next_concept_id = int(next_selection["selected"]["concept_id"])
                    topic_changed = next_concept_id != cid
                    if topic_changed:
                        topic_transition_reason = f"Sequence completed on {concept['name']}. Moving to {concepts_by_id[next_concept_id]['name']}."
            if next_selection is None:
                next_selection = _choose_question(conn,user_id,assessment,cid=cid,last_id=question_id)
                if new_rem_active:
                    topic_transition_reason = f"Remediation locked to {concept['name']} ({new_rem_prog}/2 correct)."
            if not next_selection:
                # Roll back the response, rather than corrupt continuity; a
                # missing question tier requires curator intervention.
                return jsonify({"error":"No eligible question at required topic and difficulty."}),409
            selected = next_selection["selected"]
            next_concept_id=int(selected["concept_id"])
            tm=mastery_by_id[next_concept_id]
            next_rem_mode=bool(tm["remediation_active"])
            next_target_diff=selected["difficulty"]
            next_seq_count=int(tm["sequence_count"])
            next_seq_streak=int(tm["consecutive_correct"])
            if next_rem_mode and not tm["remediation_reviewed"]:
                remediation_material = _build_concept_remediation_material(conn,concepts_by_id[next_concept_id],tm,concepts_by_id)
            else:
                remediation_material = None
            next_question_pub=_public_question(q_map[int(selected["question_id"])])
            if remediation_material:
                next_question_pub["question_text"]=""
                next_question_pub["options"]={}

        difficulty_transition = {
            "concept_id": cid,
            "before": diff_before,
            "after": new_diff,
            "changed": diff_before != new_diff,
            "reason": diff_reason,
        }
        topic_transition = {
            "from_concept_id": cid,
            "from_concept_name": concept["name"],
            "to_concept_id": next_concept_id if not is_completed else cid,
            "to_concept_name": concepts_by_id[next_concept_id]["name"] if not is_completed else concept["name"],
            "topic_changed": topic_changed,
            "reason": topic_transition_reason,
        }

        engine_trace = {
            "stark": {**stark_res.to_dict(), "previously_assessed": attempts_before > 0,
                      "item_calibrated":bool(delivered_score.get("item_calibrated")),
                      "calibration_evidence":int(delivered_score.get("calibration_evidence",0))},
            "loki": loki_res.to_dict(),
            "strange": next_selection,
            "difficulty_transition": difficulty_transition,
            "topic_transition": topic_transition,
        }

        conn.execute(
            """INSERT INTO responses
               (assessment_id, user_id, question_id, concept_id, selected_option, displayed_selected_option, displayed_correct_option, is_correct,
                response_time_sec, mastery_before, mastery_after, predicted_p_correct,
                uncertainty_before, uncertainty_after, information_gain, misconception_id,
                engine_trace_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                assessment_id, user_id, question_id, cid, selected_option, display_selected, display_correct, 1 if is_correct else 0,
                response_time_sec, stark_res.mastery_before, stark_res.mastery_after,
                stark_res.predicted_p_correct_bkt, stark_res.uncertainty_before, stark_res.uncertainty_after,
                answered_eig, loki_res.misconception_id, json.dumps(engine_trace), now_iso,
            ),
        )

        # Update running avg EIG & assessment state
        prev_avg_eig = float(assessment["avg_information_gain"] or 0.0)
        new_avg_eig = ((prev_avg_eig * (new_answered - 1)) + answered_eig) / max(1, new_answered)
        conn.execute(
            """UPDATE assessments
               SET answered_count = ?, correct_count = ?, avg_information_gain = ?,
                   status = ?, completed_at = ?,
                   current_concept_id = ?, explicit_concept_id = ?, current_difficulty = ?,
                   concept_sequence_count = ?, concept_correct_streak = ?,
                   in_remediation = ?, concept_history_json = ?
               WHERE id = ?""",
            (
                new_answered, new_correct, round(new_avg_eig, 4),
                "completed" if is_completed else "in_progress",
                now_iso if is_completed else None,
                next_concept_id, explicit_cid, next_target_diff,
                next_seq_count, next_seq_streak,
                1 if next_rem_mode else 0, json.dumps(history),
                assessment_id,
            ),
        )
        if next_selection and not is_completed:
            _save_delivery(conn,assessment_id,user_id,next_selection,explicit_cid)
        else:
            conn.execute("UPDATE assessments SET pending_question_id=NULL,pending_selection_json=NULL,option_order_json=NULL,delivery_token=NULL WHERE id=?",(assessment_id,))
        updated_assess = conn.execute("SELECT * FROM assessments WHERE id = ?", (assessment_id,)).fetchone()
        if next_selection and not is_completed:
            next_question_pub = _public_question(q_map[int(updated_assess["pending_question_id"])],_parse_order(updated_assess["option_order_json"]))
            if remediation_material:
                next_question_pub["question_text"]=""
                next_question_pub["options"]={}

        # Award XP
        xp_gain = 35 if is_correct else 12
        conn.execute("UPDATE users SET xp_points = xp_points + ? WHERE id = ?", (xp_gain, user_id))
        new_badges = _award_achievements(conn, user_id)

        conn.commit()

        # Recompute overall mastery STRICTLY over assessed concepts
        assessed_vals = [float(m["mastery_prob"]) for m in mastery_by_id.values() if int(m.get("attempts_count", 0)) > 0]
        overall_after = round((sum(assessed_vals) / len(assessed_vals)) * 100, 1) if assessed_vals else None

        return jsonify({
            "evaluation": {
                "is_correct": is_correct,
                "selected_option": display_selected,
                "correct_option": display_correct,
                "explanation": q["explanation"],
                "xp_gained": xp_gain,
                "answered_eig": answered_eig,
            },
            "engine_trace": engine_trace,
            "concept_state": {
                "concept_id": cid,
                "concept_name": concept["name"],
                "learning_state": new_state_key,
                "status_label": new_state_label,
                "current_difficulty": new_diff,
                "remediation_active": new_rem_active,
                "remediation_progress": new_rem_prog,
                "remediation_triggered": remediation_triggered,
                "remediation_exited": remediation_exited,
                "demonstrated_mastery_pct": round(stark_res.mastery_after * 100, 1),
            },
            "remediation_material": remediation_material,
            "difficulty_transition": difficulty_transition,
            "topic_transition": topic_transition,
            "new_achievements": new_badges,
            "updated_overall_mastery_pct": overall_after,
            "assessment": _assessment_meta_dict(conn, updated_assess, concepts_by_id, mastery_by_id),
            "next_question": next_question_pub,
            "next_strange_decision": next_selection,
        })
    finally:
        conn.close()


@app.route("/api/assessment/<int:assessment_id>/summary", methods=["GET"])
@require_auth
def assessment_summary(assessment_id: int):
    user_id = g.current_user["id"]
    conn = get_db()
    try:
        assessment = conn.execute(
            """
            SELECT a.*, CASE
              WHEN (SELECT COUNT(DISTINCT c.subject_id) FROM responses r JOIN concepts c ON c.id=r.concept_id WHERE r.assessment_id=a.id)>1
                THEN 'Multiple Subjects'
              ELSE COALESCE((SELECT MIN(rs.name) FROM responses r JOIN concepts c ON c.id=r.concept_id
                             JOIN subjects rs ON rs.id=c.subject_id WHERE r.assessment_id=a.id),s.name)
              END AS subject_name
            FROM assessments a
            LEFT JOIN subjects s ON s.id = a.subject_id
            WHERE a.id = ? AND a.user_id = ?
            """,
            (assessment_id, user_id),
        ).fetchone()
        if not assessment:
            return jsonify({"error": "Assessment not found"}), 404

        resp_rows = conn.execute(
            """
            SELECT r.*, q.question_text, q.difficulty, q.correct_option,
                   c.name AS concept_name, s.name AS subject_name,
                   m.title AS misconception_title, m.category AS misconception_category
            FROM responses r
            JOIN questions q ON q.id = r.question_id
            JOIN concepts c ON c.id = r.concept_id
            JOIN subjects s ON s.id = c.subject_id
            LEFT JOIN misconceptions m ON m.id = r.misconception_id
            WHERE r.assessment_id = ?
            ORDER BY r.id ASC
            """,
            (assessment_id,),
        ).fetchall()

        public_assessment={k:v for k,v in dict(assessment).items() if k not in {"option_order_json","delivery_token","pending_selection_json","pending_question_id"}}
        response_history=[]
        for row in resp_rows:
            item=dict(row)
            item["selected_option"]=item.get("displayed_selected_option") or item["selected_option"]
            item["correct_option"]=item.get("displayed_correct_option") or item["correct_option"]
            response_history.append(item)
        return jsonify({"assessment":public_assessment,"responses":response_history})
    finally:
        conn.close()


# ---------------- Engine 01: STARK Dashboard ----------------

@app.route("/api/stark/overview", methods=["GET"])
@require_auth
def stark_overview():
    user_id = _requested_student_id()

    conn = get_db()
    try:
        mastery_rows, _ = _load_mastery_rows(conn, user_id)
        summary = stark_engine.summarize_profile(mastery_rows)
        progression = _build_mastery_progression(conn, user_id)
        subject_perf = _compute_subject_performance(mastery_rows, conn, user_id)

        recent_resp = conn.execute(
            """
            SELECT r.id, r.mastery_before, r.mastery_after, r.predicted_p_correct,
                   r.uncertainty_before, r.uncertainty_after, r.is_correct, r.created_at,
                   c.name AS concept_name, q.difficulty
            FROM responses r
            JOIN concepts c ON c.id = r.concept_id
            JOIN questions q ON q.id = r.question_id
            WHERE r.user_id = ?
            ORDER BY r.id DESC
            LIMIT 12
            """,
            (user_id,),
        ).fetchall()

        overall_m = summary["overall_mastery"]
        pred_r = summary["predicted_readiness"]
        return jsonify({
            "model_metadata": stark_engine.get_model_metadata(),
            "profile": {
                "is_assessed": bool(summary["is_assessed"]),
                "assessed_concepts_count": int(summary["assessed_count"]),
                "total_concepts_count": int(summary["total_count"]),
                "state_counts": summary["state_counts"],
                "overall_mastery_pct": round(float(overall_m) * 100, 1) if overall_m is not None else None,
                "average_uncertainty_pct": round(float(summary["average_uncertainty"]) * 100, 1),
                "predicted_readiness_pct": round(float(pred_r) * 100, 1) if pred_r is not None else None,
                "strong_concepts": summary["strong_concepts"],
                "weak_concepts": summary["weak_concepts"],
                "high_uncertainty_concepts": summary["high_uncertainty_concepts"],
            },
            "concept_mastery": _display_mastery(mastery_rows),
            "subject_performance": subject_perf,
            "progression": progression,
            "recent_updates": [dict(r) for r in recent_resp],
        })
    finally:
        conn.close()


# ---------------- Engine 02: LOKI Dashboard ----------------

@app.route("/api/loki/overview", methods=["GET"])
@require_auth
def loki_overview():
    user_id = _requested_student_id()

    conn = get_db()
    try:
        detected = _load_user_detected_misconceptions(conn, user_id)
        fp = loki_engine.build_fingerprint(detected)

        # Frequency chart across misconceptions
        freq_chart = [
            {
                "label": d["title"][:28] + ("…" if len(d["title"]) > 28 else ""),
                "full_title": d["title"],
                "occurrences": int(d["occurrences"]),
                "category": d["category"],
                "concept_name": d["concept_name"],
            }
            for d in detected[:8]
        ]

        # Recent wrong responses analyzed by LOKI
        wrong_patterns = conn.execute(
            """
            SELECT r.id, COALESCE(r.displayed_selected_option,r.selected_option) AS selected_option, COALESCE(r.displayed_correct_option,q.correct_option) AS correct_option, q.question_text, q.difficulty,
                   c.name AS concept_name, s.name AS subject_name,
                   m.title AS misconception_title, m.category, m.why_it_happens, m.corrective_tip,
                   r.created_at
            FROM responses r
            JOIN questions q ON q.id = r.question_id
            JOIN concepts c ON c.id = r.concept_id
            JOIN subjects s ON s.id = c.subject_id
            LEFT JOIN misconceptions m ON m.id = r.misconception_id
            WHERE r.user_id = ? AND r.is_correct = 0
            ORDER BY r.id DESC
            LIMIT 10
            """,
            (user_id,),
        ).fetchall()

        return jsonify({
            "model_metadata": {
                "engine": loki_engine.ENGINE_NAME,
                "model_type": loki_engine.MODEL_TYPE,
                "transparency_note": (
                    "Distractor-level misconception detection uses curated deterministic "
                    "mapping rules and occurrence-frequency fingerprinting."
                ),
            },
            "fingerprint": fp,
            "detected_misconceptions": detected,
            "frequency_chart": freq_chart,
            "incorrect_patterns": [dict(w) for w in wrong_patterns],
        })
    finally:
        conn.close()


@app.route("/api/loki/resolve/<int:detection_id>", methods=["POST"])
@require_auth
def resolve_misconception(detection_id: int):
    conn = get_db()
    try:
        row = conn.execute("""SELECT sm.remediation_active,dm.resolved FROM detected_misconceptions dm
            JOIN misconceptions m ON m.id=dm.misconception_id
            JOIN student_mastery sm ON sm.user_id=dm.user_id AND sm.concept_id=m.concept_id
            WHERE dm.id=? AND dm.user_id=?""",(detection_id,g.current_user["id"])).fetchone()
        if not row:
            return jsonify({"error":"Misconception not found."}),404
        if not row["resolved"]:
            return jsonify({"error":"Complete targeted recovery with distinct diagnostic items to resolve this misconception."}),409
        return jsonify({"ok": True})
    finally:
        conn.close()


# ---------------- Engine 03: STRANGE Dashboard ----------------

@app.route("/api/strange/overview", methods=["GET"])
@require_auth
def strange_overview():
    user_id = _requested_student_id()

    conn = get_db()
    try:
        concepts, concepts_by_id = _load_concepts_by_id(conn)
        _, mastery_by_id = _load_mastery_rows(conn, user_id)
        questions = _load_questions(conn,user_id)
        detected = _load_user_detected_misconceptions(conn, user_id)
        active_misc_concepts = {int(m["concept_id"]) for m in detected if not m.get("resolved", 0)}
        misc_counts_by_concept: Dict[int, int] = {}
        for m in detected:
            if not m.get("resolved", 0):
                cid = int(m["concept_id"])
                misc_counts_by_concept[cid] = misc_counts_by_concept.get(cid, 0) + int(m["occurrences"])

        recent_global = _get_recent_global_counts(conn, user_id)
        rem_concepts = [int(cid) for cid, m in mastery_by_id.items() if m.get("remediation_active")]
        active_sess=conn.execute("SELECT * FROM assessments WHERE user_id=? AND status='in_progress' ORDER BY id DESC LIMIT 1",(user_id,)).fetchone()
        overview_lock_cid = int(active_sess["current_concept_id"]) if active_sess and active_sess["current_concept_id"] else (rem_concepts[0] if rem_concepts else None)
        overview_rem_mode = bool(overview_lock_cid and mastery_by_id[overview_lock_cid]["remediation_active"])
        overview_target_diff = "easy" if overview_rem_mode else (mastery_by_id[overview_lock_cid]["current_difficulty"] if overview_lock_cid else None)
        ranked = strange_engine.rank_questions(
            questions=questions,
            mastery_by_concept=mastery_by_id,
            concepts_by_id=concepts_by_id,
            active_misconception_concepts=active_misc_concepts,
            answered_in_session=set(),
            recently_answered_global=recent_global,
            locked_concept_id=overview_lock_cid,
            remediation_mode=overview_rem_mode,
            target_difficulty=overview_target_diff,
            top_k=6,
        )
        filter_info = strange_engine.filter_eligible_questions(
            questions=questions if overview_lock_cid else strange_engine._match_concept_difficulty(questions,mastery_by_id),
            answered_in_session=set(),
            locked_concept_id=overview_lock_cid,
            remediation_mode=overview_rem_mode,
            target_difficulty=overview_target_diff,
        )

        q_map = {int(q["id"]): q for q in questions}
        next_question_detail = None
        if ranked:
            top_q = q_map[ranked[0].question_id]
            next_question_detail = {
                "score_breakdown": ranked[0].to_dict(),
                "question": {**_public_question(top_q),"options":{}},
            }
            if overview_rem_mode and not mastery_by_id[overview_lock_cid]["remediation_reviewed"]:
                next_question_detail["question"]["question_text"] = "Review foundational material before guided practice."
                next_question_detail["question"]["options"] = {}

        roadmap = strange_engine.generate_roadmap(concepts, mastery_by_id, misc_counts_by_concept)

        return jsonify({
            "model_metadata": {
                "engine": strange_engine.ENGINE_NAME,
                "model_type": strange_engine.MODEL_TYPE,
                "formula": "Stage 1: Remediation & Topic Continuity Lock → Target Difficulty | Stage 2: 0.30·EIG + 0.22·Weakness + 0.28·DifficultyMatch + MiscBoost − RepPenalty",
                "active_constraints": filter_info["constraints"],
                "remediation_locked": bool(filter_info["remediation_locked"]),
                "continuity_locked": bool(filter_info["continuity_locked"]),
            },
            "next_best_question": next_question_detail,
            "ranked_candidates": [c.to_dict() for c in ranked],
            "roadmap": roadmap,
        })
    finally:
        conn.close()


# ---------------- Teacher Dashboard ----------------

@app.route("/api/teacher/overview", methods=["GET"])
@require_role("teacher")
def teacher_overview():
    conn = get_db()
    try:
        roster=_teacher_scope(conn)
        students = conn.execute(
            f"SELECT * FROM users WHERE role = 'student' AND id IN {roster} ORDER BY name"
        ).fetchall()

        student_cards = []
        at_risk = []
        for s in students:
            uid = int(s["id"])
            m_avg = conn.execute(
                "SELECT AVG(mastery_prob), AVG(uncertainty), COUNT(*) FROM student_mastery WHERE user_id = ? AND attempts_count > 0",
                (uid,),
            ).fetchone()
            r_agg = conn.execute(
                "SELECT COUNT(*) AS total, COALESCE(SUM(is_correct), 0) AS correct FROM responses WHERE user_id = ?",
                (uid,),
            ).fetchone()
            misc_agg = conn.execute(
                "SELECT COUNT(*) FROM detected_misconceptions WHERE user_id = ? AND resolved = 0",
                (uid,),
            ).fetchone()[0]
            rem_agg = conn.execute(
                "SELECT COUNT(*) FROM student_mastery WHERE user_id = ? AND remediation_active = 1",
                (uid,),
            ).fetchone()[0]
            weak_c = conn.execute(
                """
                SELECT c.name, sm.mastery_prob FROM student_mastery sm
                JOIN concepts c ON c.id = sm.concept_id
                WHERE sm.user_id = ? AND sm.attempts_count > 0 ORDER BY sm.mastery_prob ASC LIMIT 1
                """,
                (uid,),
            ).fetchone()

            assessed_c = int(m_avg[2] or 0)
            total_ans = int(r_agg["total"])
            correct_ans = int(r_agg["correct"])
            if assessed_c == 0 or total_ans == 0:
                mastery_pct = None
                unc_pct = 100.0
                acc_pct = None
                status = "Not Assessed"
                intervention = "Awaiting first adaptive diagnostic session."
            else:
                mastery_pct = round(float(m_avg[0]) * 100, 1)
                unc_pct = round(float(m_avg[1]) * 100, 1)
                acc_pct = round((correct_ans / total_ans) * 100, 1)
                status = (
                    "Support Needed"
                    if (mastery_pct < 50 or misc_agg >= 4 or rem_agg >= 2)
                    else ("On Track" if mastery_pct >= 68 else "Developing")
                )
                intervention = (
                    f"Assign guided remediation on {weak_c['name']} and review recurring distractor errors."
                    if status == "Support Needed" and weak_c
                    else "Continue adaptive stretch pathway."
                )

            card = {
                "id": uid,
                "name": s["name"],
                "email": s["email"],
                "avatar_initials": s["avatar_initials"],
                "grade_level": s["grade_level"],
                "is_assessed": assessed_c > 0,
                "overall_mastery_pct": mastery_pct,
                "uncertainty_pct": unc_pct,
                "accuracy_pct": acc_pct,
                "total_answered": total_ans,
                "active_misconceptions": int(misc_agg),
                "remediation_concepts": int(rem_agg),
                "streak_days": int(s["streak_days"]),
                "weakest_concept": weak_c["name"] if weak_c else "Not Assessed",
                "weakest_mastery_pct": round(float(weak_c["mastery_prob"]) * 100, 1) if weak_c else None,
                "status": status,
                "intervention": intervention,
            }
            student_cards.append(card)
            if status == "Support Needed":
                at_risk.append(card)

        student_cards.sort(key=lambda x: (x["overall_mastery_pct"] is not None, x["overall_mastery_pct"] or -1), reverse=True)
        at_risk.sort(key=lambda x: x["overall_mastery_pct"] if x["overall_mastery_pct"] is not None else 999)

        concept_class = conn.execute(
            f"""
            SELECT c.id, c.name, s.name AS subject_name, s.accent_color,
                   AVG(CASE WHEN sm.attempts_count > 0 THEN sm.mastery_prob END) AS avg_mastery,
                   AVG(CASE WHEN sm.attempts_count > 0 THEN sm.uncertainty END) AS avg_uncertainty,
                   SUM(sm.attempts_count) AS total_attempts
            FROM student_mastery sm
            JOIN concepts c ON c.id = sm.concept_id
            JOIN subjects s ON s.id = c.subject_id
            WHERE sm.user_id IN {roster}
            GROUP BY c.id
            ORDER BY CASE WHEN avg_mastery IS NULL THEN 1 ELSE 0 END, avg_mastery ASC
            """
        ).fetchall()

        top_misc = conn.execute(
            f"""
            SELECT m.title, m.category, c.name AS concept_name, s.name AS subject_name,
                   SUM(dm.occurrences) AS total_occurrences,
                   COUNT(DISTINCT dm.user_id) AS affected_students,
                   m.corrective_tip
            FROM detected_misconceptions dm
            JOIN misconceptions m ON m.id = dm.misconception_id
            JOIN concepts c ON c.id = m.concept_id
            JOIN subjects s ON s.id = c.subject_id
            WHERE dm.user_id IN {roster}
            GROUP BY m.id
            ORDER BY total_occurrences DESC
            LIMIT 8
            """
        ).fetchall()

        class_subject = conn.execute(
            f"""
            SELECT s.name AS subject_name, s.accent_color,
                   AVG(CASE WHEN sm.attempts_count > 0 THEN sm.mastery_prob END) * 100 AS mastery_pct
            FROM student_mastery sm
            JOIN concepts c ON c.id = sm.concept_id
            JOIN subjects s ON s.id = c.subject_id
            WHERE sm.user_id IN {roster}
            GROUP BY s.id
            ORDER BY s.id
            """
        ).fetchall()

        total_responses = conn.execute(f"SELECT COUNT(*) FROM responses WHERE user_id IN {roster}").fetchone()[0]
        assessed_students = [s for s in student_cards if s["overall_mastery_pct"] is not None]
        class_avg_mastery = (
            round(sum(s["overall_mastery_pct"] for s in assessed_students) / len(assessed_students), 1)
            if assessed_students else None
        )
        class_avg_acc = (
            round(sum(s["accuracy_pct"] for s in assessed_students if s["accuracy_pct"] is not None) / len(assessed_students), 1)
            if assessed_students else None
        )

        return jsonify({
            "summary": {
                "total_students": len(student_cards),
                "assessed_students": len(assessed_students),
                "at_risk_count": len(at_risk),
                "class_avg_mastery_pct": class_avg_mastery,
                "class_avg_accuracy_pct": class_avg_acc,
                "total_responses": int(total_responses),
            },
            "students": student_cards,
            "at_risk_students": at_risk,
            "concept_understanding": [
                {
                    "concept_id": int(r["id"]),
                    "concept_name": r["name"],
                    "subject_name": r["subject_name"],
                    "accent_color": r["accent_color"],
                    "avg_mastery_pct": round(float(r["avg_mastery"]) * 100, 1) if r["avg_mastery"] is not None else None,
                    "avg_uncertainty_pct": round(float(r["avg_uncertainty"]) * 100, 1) if r["avg_uncertainty"] is not None else 100.0,
                    "total_attempts": int(r["total_attempts"] or 0),
                }
                for r in concept_class
            ],
            "subject_overview": [
                {
                    "subject_name": r["subject_name"],
                    "accent_color": r["accent_color"],
                    "mastery_pct": round(float(r["mastery_pct"]), 1) if r["mastery_pct"] is not None else None,
                    "is_assessed": r["mastery_pct"] is not None,
                }
                for r in class_subject
            ],
            "frequent_misconceptions": [dict(r) for r in top_misc],
        })
    finally:
        conn.close()


# ---------------- Analytics Page ----------------

@app.route("/api/analytics/overview", methods=["GET"])
@require_auth
def analytics_overview():
    is_teacher = g.current_user["role"] == "teacher"
    user_id = g.current_user["id"]
    conn = get_db()
    try:
        if is_teacher:
            roster=_teacher_scope(conn)
            # Roster-scoped analytics
            subject_rows = conn.execute(
                f"""
                SELECT s.name AS subject_name, s.accent_color,
                       AVG(CASE WHEN sm.attempts_count > 0 THEN sm.mastery_prob END) * 100 AS mastery_pct,
                       SUM(sm.correct_count) AS correct,
                       SUM(sm.attempts_count) AS total
                FROM student_mastery sm
                JOIN concepts c ON c.id = sm.concept_id
                JOIN subjects s ON s.id = c.subject_id
                WHERE sm.user_id IN {roster}
                GROUP BY s.id
                """
            ).fetchall()
            misc_dist = conn.execute(
                f"""
                SELECT m.category, SUM(dm.occurrences) AS count
                FROM detected_misconceptions dm
                JOIN misconceptions m ON m.id = dm.misconception_id
                WHERE dm.user_id IN {roster}
                GROUP BY m.category
                ORDER BY count DESC
                """
            ).fetchall()
            diff_breakdown = conn.execute(
                f"""
                SELECT q.difficulty,
                       SUM(CASE WHEN r.is_correct = 1 THEN 1 ELSE 0 END) AS correct,
                       SUM(CASE WHEN r.is_correct = 0 THEN 1 ELSE 0 END) AS incorrect
                FROM responses r
                JOIN questions q ON q.id = r.question_id
                WHERE r.user_id IN {roster}
                GROUP BY q.difficulty
                """
            ).fetchall()
            resp_totals = conn.execute(
                f"SELECT SUM(is_correct) AS correct, SUM(CASE WHEN is_correct=0 THEN 1 ELSE 0 END) AS incorrect FROM responses WHERE user_id IN {roster}"
            ).fetchone()
            daily_trend = conn.execute(
                f"""
                SELECT substr(created_at, 1, 10) AS day,
                       AVG(mastery_after) * 100 AS avg_mastery_pct,
                       AVG(is_correct) * 100 AS accuracy_pct,
                       COUNT(*) AS count
                FROM responses
                WHERE user_id IN {roster}
                GROUP BY day
                ORDER BY day ASC
                """
            ).fetchall()
            progression = [
                {
                    "label": r["day"][5:],
                    "overall_mastery": round(float(r["avg_mastery_pct"]), 1),
                    "accuracy": round(float(r["accuracy_pct"]), 1),
                    "count": int(r["count"]),
                }
                for r in daily_trend
            ]
            subject_perf = [
                {
                    "subject_name": r["subject_name"],
                    "accent_color": r["accent_color"],
                    "mastery_pct": round(float(r["mastery_pct"]), 1) if r["mastery_pct"] is not None else None,
                    "accuracy_pct": round((int(r["correct"] or 0) / int(r["total"])) * 100, 1) if int(r["total"] or 0) > 0 else None,
                }
                for r in subject_rows
            ]
        else:
            mastery_rows, _ = _load_mastery_rows(conn, user_id)
            subject_perf = _compute_subject_performance(mastery_rows, conn, user_id)
            progression = _build_mastery_progression(conn, user_id)
            misc_dist = conn.execute(
                """
                SELECT m.category, SUM(dm.occurrences) AS count
                FROM detected_misconceptions dm
                JOIN misconceptions m ON m.id = dm.misconception_id
                WHERE dm.user_id = ?
                GROUP BY m.category
                ORDER BY count DESC
                """,
                (user_id,),
            ).fetchall()
            diff_breakdown = conn.execute(
                """
                SELECT q.difficulty,
                       SUM(CASE WHEN r.is_correct = 1 THEN 1 ELSE 0 END) AS correct,
                       SUM(CASE WHEN r.is_correct = 0 THEN 1 ELSE 0 END) AS incorrect
                FROM responses r
                JOIN questions q ON q.id = r.question_id
                WHERE r.user_id = ?
                GROUP BY q.difficulty
                """,
                (user_id,),
            ).fetchall()
            resp_totals = conn.execute(
                """
                SELECT COALESCE(SUM(is_correct), 0) AS correct,
                       COALESCE(SUM(CASE WHEN is_correct=0 THEN 1 ELSE 0 END), 0) AS incorrect
                FROM responses WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()

        correct_total = int(resp_totals["correct"] or 0)
        incorrect_total = int(resp_totals["incorrect"] or 0)

        return jsonify({
            "scope": "Assigned Cohort Analytics" if is_teacher else "Personal Learning Analytics",
            "progression": progression,
            "subject_performance": subject_perf,
            "correct_vs_incorrect": [
                {"name": "Correct", "value": correct_total, "color": "#38bdf8"},
                {"name": "Incorrect", "value": incorrect_total, "color": "#a855f7"},
            ],
            "difficulty_breakdown": [dict(r) for r in diff_breakdown],
            "misconception_distribution": [dict(r) for r in misc_dist],
            "stark_model_metrics": stark_engine.get_model_metadata()["logreg_status"],
        })
    finally:
        conn.close()


# ---------------- Optional Static Frontend Serving ----------------

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path: str):
    if FRONTEND_DIST.exists():
        target = FRONTEND_DIST / path
        if path and target.exists() and target.is_file():
            return send_from_directory(str(FRONTEND_DIST), path)
        index = FRONTEND_DIST / "index.html"
        if index.exists():
            return send_from_directory(str(FRONTEND_DIST), "index.html")
    return jsonify({
        "message": "TRINIVEX BY STARKTECH API is running. Start the Vite dev server or build frontend/dist."
    })


bootstrap_system()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
