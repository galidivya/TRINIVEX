"""ENGINE 03: STRANGE — Intelligent Question Selection & Adaptive Learning Engine.

Model transparency:
- Two-stage adaptive policy:
  Stage 1 (Hard Constraints — applied BEFORE ranking):
    1. Remediation lock: when a concept is in remediation, ONLY questions from
       that concept (preferring easier/foundational difficulty) are eligible.
    2. Topic-continuity lock: during an active concept learning sequence (or
       explicit concept drill), ONLY questions from the current concept are
       eligible so EIG never triggers random topic switching.
    3. Target-difficulty matching: selects questions matching the concept's
       current adaptive difficulty level (or nearest tier if exhausted).
  Stage 2 (Ranking — applied ONLY over eligible candidates):
    1. Expected Information Gain (EIG) — reduces knowledge uncertainty fastest
    2. Weak-concept prioritization — elevates low-mastery skills
    3. Difficulty matching (target tier + ZPD P(correct) ~ 0.62)
    4. Misconception remediation boost — targets LOKI-flagged active errors
    5. Anti-repetition penalty — avoids recently seen or duplicate items
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Set

from .stark_engine import BKTParams, StarkEngine, binary_entropy, clamp_prob


@dataclass
class CandidateScore:
    question_id: int
    concept_id: int
    concept_name: str
    subject_name: str
    difficulty: str
    difficulty_value: float
    predicted_p_correct: float
    current_mastery: Optional[float]
    is_assessed: bool
    current_entropy: float
    expected_entropy_after: float
    expected_information_gain: float
    weakness_priority: float
    misconception_boost: float
    difficulty_match: float
    repetition_penalty: float
    total_score: float
    continuity_locked: bool
    remediation_locked: bool
    target_difficulty: Optional[str]
    reason: str
    item_base_p_g: float = 0.22
    item_base_p_s: float = 0.10
    item_calibrated: bool = False
    calibration_evidence: int = 0

    def to_dict(self) -> Dict:
        return asdict(self)


DIFF_ORDER = {"easy": 1.0, "medium": 2.0, "hard": 3.0}


class StrangeEngine:
    """STRANGE dynamically selects the highest-value eligible next question."""

    ENGINE_NAME = "STRANGE"
    MODEL_TYPE = "Constraint-First Topic Continuity + EIG Adaptive Policy"

    def __init__(self, stark_engine: StarkEngine) -> None:
        self.stark = stark_engine

    def expected_information_gain(
        self,
        mastery_prob: float,
        bkt_params: BKTParams,
        difficulty_value: float,
    ) -> Dict[str, float]:
        """Compute expected reduction in binary entropy H(L) from asking a question."""
        p_l = clamp_prob(mastery_prob, 0.01)
        h_before = binary_entropy(p_l)

        p_correct = self.stark.predict_correctness(p_l, bkt_params, difficulty_value)
        p_wrong = 1.0 - p_correct

        adj = self.stark.difficulty_params(bkt_params, difficulty_value)

        post_correct = self.stark.bkt_posterior(p_l, True, adj)
        post_wrong = self.stark.bkt_posterior(p_l, False, adj)

        h_after_correct = binary_entropy(post_correct)
        h_after_wrong = binary_entropy(post_wrong)

        expected_h_after = p_correct * h_after_correct + p_wrong * h_after_wrong
        eig = max(0.0, h_before - expected_h_after)

        return {
            "h_before": round(h_before, 4),
            "expected_h_after": round(expected_h_after, 4),
            "eig": round(eig, 4),
            "p_correct": round(p_correct, 4),
        }

    def recommended_difficulty(self, mastery_prob: float) -> str:
        if mastery_prob < 0.42:
            return "easy"
        if mastery_prob < 0.72:
            return "medium"
        return "hard"

    def _build_reason(
        self,
        concept_name: str,
        difficulty: str,
        mastery: float,
        is_assessed: bool,
        eig: float,
        misc_boost: float,
        p_correct: float,
        recent_flag: bool,
        continuity_locked: bool,
        remediation_locked: bool,
        target_difficulty: Optional[str],
    ) -> str:
        mastery_str = f"mastery {mastery*100:.0f}%" if is_assessed else "Not Assessed yet"
        parts = [f"Targets {concept_name} ({difficulty}, {mastery_str})"]
        if remediation_locked:
            parts.append("locked in remediation mode (foundational practice first)")
        elif continuity_locked:
            parts.append("topic-continuity lock active (completing current concept sequence)")
        if target_difficulty and difficulty == target_difficulty:
            parts.append(f"matched to target difficulty '{target_difficulty}'")
        parts.append(f"EIG={eig:.3f} bits")
        if misc_boost > 0 and not remediation_locked:
            parts.append("prioritized to resolve a LOKI-detected misconception")
        elif is_assessed and mastery < 0.45 and not remediation_locked:
            parts.append("prioritized as a weak concept needing reinforcement")
        elif 0.50 <= p_correct <= 0.75:
            parts.append("near optimal challenge zone (ZPD)")
        if recent_flag:
            parts.append("(penalized for prior exposure)")
        return "; ".join(parts) + "."

    def filter_eligible_questions(
        self,
        questions: List[Dict],
        answered_in_session: Set[int],
        subject_filter_id: Optional[int] = None,
        locked_concept_id: Optional[int] = None,
        remediation_mode: bool = False,
        target_difficulty: Optional[str] = None,
        last_question_id: Optional[int] = None,
        exclude_concept_ids: Optional[Set[int]] = None,
    ) -> Dict[str, object]:
        """Stage 1: Apply hard remediation, topic-continuity, and difficulty constraints BEFORE ranking."""
        constraints: List[str] = []

        # Never widen an active topic or skip a difficulty tier merely
        # because its unseen questions are exhausted.
        if locked_concept_id is not None:
            pool = [q for q in questions if int(q["concept_id"]) == int(locked_concept_id)]
            constraints.append(f"{'remediation_lock' if remediation_mode else 'topic_continuity_lock'}:concept={locked_concept_id}")
            if remediation_mode:
                target_difficulty = "easy"
            if target_difficulty:
                pool = [q for q in pool if q["difficulty"] == target_difficulty]
                constraints.append(f"difficulty_match:{target_difficulty}")
            non_last = [q for q in pool if int(q["id"]) != last_question_id]
            if non_last:
                pool = non_last
            eligible = [q for q in pool if int(q["id"]) not in answered_in_session]
            if not eligible and pool:
                eligible = pool
                constraints.append("same_tier_review_when_unseen_exhausted")
        else:
            pool = [q for q in questions if not subject_filter_id or int(q["subject_id"]) == int(subject_filter_id)]
            if subject_filter_id:
                constraints.append(f"subject_filter:{subject_filter_id}")
            fresh = [q for q in pool if int(q["concept_id"]) not in (exclude_concept_ids or set())]
            if fresh:
                pool = fresh
                constraints.append("prefer_unvisited_concepts")
            eligible = [q for q in pool if int(q["id"]) not in answered_in_session] or pool

        return {
            "eligible": eligible,
            "constraints": constraints,
            "remediation_locked": bool(locked_concept_id is not None and remediation_mode),
            "continuity_locked": bool(locked_concept_id is not None),
        }

    @staticmethod
    def _match_concept_difficulty(questions, mastery_by_concept):
        return [q for q in questions if q["difficulty"] == (
            "easy" if not mastery_by_concept.get(int(q["concept_id"]), {}).get("attempts_count")
            or mastery_by_concept.get(int(q["concept_id"]), {}).get("remediation_active")
            else mastery_by_concept.get(int(q["concept_id"]), {}).get("current_difficulty", "easy")
        )]

    def rank_questions(
        self,
        questions: List[Dict],
        mastery_by_concept: Dict[int, Dict],
        concepts_by_id: Dict[int, Dict],
        active_misconception_concepts: Set[int],
        answered_in_session: Set[int],
        recently_answered_global: Dict[int, int],
        subject_filter_id: Optional[int] = None,
        preferred_concept_id: Optional[int] = None,
        locked_concept_id: Optional[int] = None,
        remediation_mode: bool = False,
        target_difficulty: Optional[str] = None,
        last_question_id: Optional[int] = None,
        exclude_concept_ids: Optional[Set[int]] = None,
        top_k: int = 5,
    ) -> List[CandidateScore]:
        """Score and rank ONLY constraint-eligible questions using EIG + adaptive policy."""
        # If preferred_concept_id is supplied without an explicit lock, treat it as a hard lock
        # only when requested via locked_concept_id (or keep soft boost for overview previews).
        effective_lock = locked_concept_id
        if effective_lock is None:
            questions = self._match_concept_difficulty(questions, mastery_by_concept)
        filter_result = self.filter_eligible_questions(
            questions=questions,
            answered_in_session=answered_in_session,
            subject_filter_id=subject_filter_id,
            locked_concept_id=effective_lock,
            remediation_mode=remediation_mode,
            target_difficulty=target_difficulty,
            last_question_id=last_question_id,
            exclude_concept_ids=exclude_concept_ids,
        )
        eligible = filter_result["eligible"]
        continuity_locked = bool(filter_result["continuity_locked"])
        remediation_locked = bool(filter_result["remediation_locked"])

        candidates: List[CandidateScore] = []
        for q in eligible:
            qid = int(q["id"])
            cid = int(q["concept_id"])
            concept = concepts_by_id.get(cid, {})
            mastery_row = mastery_by_concept.get(cid, {})
            # Internal BKT probability (kept separate from displayed mastery when unassessed)
            mastery_prob = float(mastery_row.get("mastery_prob", concept.get("bkt_p_l0", 0.35)))
            is_assessed = int(mastery_row.get("attempts_count", 0)) > 0
            diff_str = str(q["difficulty"]).lower()
            diff_val = float(q["difficulty_value"])

            # Respect each concept's own saved difficulty when comparing unlocked candidates
            concept_target_diff = (
                target_difficulty
                if (target_difficulty and continuity_locked)
                else str(mastery_row.get("current_difficulty") or ("easy" if not is_assessed else self.recommended_difficulty(mastery_prob)))
            )
            target_val = DIFF_ORDER.get(concept_target_diff, 1.0)

            bkt_params = BKTParams(
                p_l0=float(concept.get("bkt_p_l0", 0.35)),
                p_t=float(concept.get("bkt_p_t", 0.14)),
                p_g=float(q.get("item_base_p_g",concept.get("bkt_p_g", 0.22))),
                p_s=float(q.get("item_base_p_s",concept.get("bkt_p_s", 0.10))),
            )

            info = self.expected_information_gain(mastery_prob, bkt_params, diff_val)
            eig = info["eig"]
            p_correct = info["p_correct"]

            # Normalized scoring components (all 5 required signals)
            eig_norm = min(1.0, eig / 0.32)
            weakness_priority = (1.0 - mastery_prob) if is_assessed else 0.55
            concept_in_misc = cid in active_misconception_concepts or bool(mastery_row.get("remediation_active", 0))
            misc_boost = 0.30 if remediation_locked else (0.25 if concept_in_misc else 0.0)

            # Difficulty match blends target-tier closeness (65%) and ZPD P(correct)~0.62 (35%)
            tier_match = max(0.0, 1.0 - 0.5 * abs(diff_val - target_val))
            zpd_match = max(0.0, 1.0 - abs(p_correct - 0.62) / 0.62)
            difficulty_match = 0.65 * tier_match + 0.35 * zpd_match

            focus_bonus = 0.20 if (preferred_concept_id and cid == int(preferred_concept_id) and not continuity_locked) else 0.0
            global_seen_count = int(recently_answered_global.get(qid, 0))
            session_repeat_penalty = 0.25 if (qid in answered_in_session) else 0.0
            rep_penalty = min(0.60, 0.18 * global_seen_count + session_repeat_penalty)

            # Weighted composite utility score (applied ONLY AFTER hard constraints)
            total = (
                0.30 * eig_norm
                + 0.22 * weakness_priority
                + 0.28 * difficulty_match
                + misc_boost
                + focus_bonus
                - rep_penalty
            )

            reason = self._build_reason(
                concept_name=str(concept.get("name", f"Concept {cid}")),
                difficulty=diff_str,
                mastery=mastery_prob,
                is_assessed=is_assessed,
                eig=eig,
                misc_boost=misc_boost,
                p_correct=p_correct,
                recent_flag=global_seen_count > 0 or qid in answered_in_session,
                continuity_locked=continuity_locked,
                remediation_locked=remediation_locked,
                target_difficulty=concept_target_diff,
            )

            calibrated=bool(q.get("item_calibrated",False))
            evidence=int(q.get("calibration_evidence",0))
            reason += (" Item observation parameters estimated with cohort-separated shrinkage."
                       if calibrated else " Sparse item evidence: using concept-level priors.")

            candidates.append(
                CandidateScore(
                    question_id=qid,
                    concept_id=cid,
                    concept_name=str(concept.get("name", f"Concept {cid}")),
                    subject_name=str(q.get("subject_name", concept.get("subject_name", ""))),
                    difficulty=diff_str,
                    difficulty_value=diff_val,
                    predicted_p_correct=p_correct,
                    current_mastery=round(mastery_prob, 4) if is_assessed else None,
                    is_assessed=is_assessed,
                    current_entropy=info["h_before"],
                    expected_entropy_after=info["expected_h_after"],
                    expected_information_gain=eig,
                    weakness_priority=round(weakness_priority, 4),
                    misconception_boost=round(misc_boost, 4),
                    difficulty_match=round(difficulty_match, 4),
                    repetition_penalty=round(rep_penalty, 4),
                    total_score=round(total, 4),
                    continuity_locked=continuity_locked,
                    remediation_locked=remediation_locked,
                    target_difficulty=concept_target_diff,
                    reason=reason,
                    item_base_p_g=bkt_params.p_g, item_base_p_s=bkt_params.p_s,
                    item_calibrated=calibrated, calibration_evidence=evidence,
                )
            )

        candidates.sort(key=lambda c: c.total_score, reverse=True)
        return candidates[:top_k] if top_k > 0 else candidates

    def select_next_question(
        self,
        questions: List[Dict],
        mastery_by_concept: Dict[int, Dict],
        concepts_by_id: Dict[int, Dict],
        active_misconception_concepts: Set[int],
        answered_in_session: Set[int],
        recently_answered_global: Dict[int, int],
        subject_filter_id: Optional[int] = None,
        preferred_concept_id: Optional[int] = None,
        locked_concept_id: Optional[int] = None,
        remediation_mode: bool = False,
        target_difficulty: Optional[str] = None,
        last_question_id: Optional[int] = None,
        exclude_concept_ids: Optional[Set[int]] = None,
    ) -> Optional[Dict[str, object]]:
        """Pick the highest-value constraint-eligible question with full decision trace."""
        if locked_concept_id is None:
            questions = self._match_concept_difficulty(questions, mastery_by_concept)
        filter_info = self.filter_eligible_questions(
            questions=questions,
            answered_in_session=answered_in_session,
            subject_filter_id=subject_filter_id,
            locked_concept_id=locked_concept_id,
            remediation_mode=remediation_mode,
            target_difficulty=target_difficulty,
            last_question_id=last_question_id,
            exclude_concept_ids=exclude_concept_ids,
        )
        ranked = self.rank_questions(
            questions=questions,
            mastery_by_concept=mastery_by_concept,
            concepts_by_id=concepts_by_id,
            active_misconception_concepts=active_misconception_concepts,
            answered_in_session=answered_in_session,
            recently_answered_global=recently_answered_global,
            subject_filter_id=subject_filter_id,
            preferred_concept_id=preferred_concept_id,
            locked_concept_id=locked_concept_id,
            remediation_mode=remediation_mode,
            target_difficulty=target_difficulty,
            last_question_id=last_question_id,
            exclude_concept_ids=exclude_concept_ids,
            top_k=5,
        )
        if not ranked:
            return None

        best = ranked[0]
        return {
            "engine": self.ENGINE_NAME,
            "model_type": self.MODEL_TYPE,
            "selected": best.to_dict(),
            "alternatives": [c.to_dict() for c in ranked[1:]],
            "adaptive_difficulty": best.difficulty,
            "summary_reason": best.reason,
            "selection_constraints": filter_info["constraints"],
            "eligible_pool_size": len(filter_info["eligible"]),
            "continuity_locked": bool(filter_info["continuity_locked"]),
            "remediation_locked": bool(filter_info["remediation_locked"]),
        }

    def generate_roadmap(
        self,
        concepts: List[Dict],
        mastery_by_concept: Dict[int, Dict],
        misconception_counts_by_concept: Dict[int, int],
    ) -> List[Dict[str, object]]:
        """Build a prioritized learning roadmap respecting unassessed & remediation states."""
        items: List[Dict[str, object]] = []
        for c in concepts:
            cid = int(c["id"])
            m = mastery_by_concept.get(cid, {})
            attempts = int(m.get("attempts_count", 0))
            is_assessed = attempts > 0
            rem_active = bool(m.get("remediation_active", 0))
            mastery_internal = float(m.get("mastery_prob", c.get("bkt_p_l0", 0.35)))
            unc = float(m.get("uncertainty", 1.0 if not is_assessed else 0.9))
            misc_count = int(misconception_counts_by_concept.get(cid, 0))
            saved_diff = str(m.get("current_difficulty") or "easy")
            rec_diff = "easy" if (not is_assessed or rem_active) else saved_diff

            if not is_assessed:
                priority = "Not Assessed"
                learning_state = "not_assessed"
                action = "Begin foundational diagnostic to establish baseline"
                urgency = 0.52  # After active remediation & weak assessed concepts
                est_qs = 3
                displayed_mastery = None
            elif rem_active:
                priority = "Remediation"
                learning_state = "remediation"
                action = "Review foundational explanation & complete easier guided practice"
                urgency = 0.95 + min(0.05, misc_count * 0.01)
                est_qs = max(2, 2 - int(m.get("remediation_progress", 0)))
                displayed_mastery = round(mastery_internal, 4)
            elif m.get("learning_state") == "mastered":
                priority = "Maintain"
                learning_state = "mastered"
                action = "Concept mastered — light spaced review preserves retention"
                urgency = 0.12
                est_qs = 0
                displayed_mastery = round(mastery_internal, 4)
            elif mastery_internal >= 0.50:
                priority = "Developing"
                learning_state = "developing"
                action = "Continue same-topic sequence to reach mastery"
                urgency = (1.0 - mastery_internal) * 0.65 + unc * 0.20
                est_qs = max(1, int(round((0.80 - mastery_internal) / max(0.06, float(c.get("bkt_p_t", 0.14))))))
                displayed_mastery = round(mastery_internal, 4)
            else:
                priority = "Learning"
                learning_state = "learning"
                action = "Build fluency with targeted same-concept practice"
                urgency = 0.72 + (1.0 - mastery_internal) * 0.18 + min(0.08, misc_count * 0.02)
                est_qs = max(1, int(round((0.80 - mastery_internal) / max(0.06, float(c.get("bkt_p_t", 0.14))))))
                displayed_mastery = round(mastery_internal, 4)

            items.append({
                "concept_id": cid,
                "concept_code": c["code"],
                "concept_name": c["name"],
                "subject_id": int(c["subject_id"]),
                "subject_name": c.get("subject_name", ""),
                "is_assessed": is_assessed,
                "learning_state": learning_state,
                "mastery_prob": displayed_mastery,
                "uncertainty": round(unc, 4),
                "active_misconceptions": misc_count,
                "remediation_active": rem_active,
                "recommended_difficulty": rec_diff,
                "urgency_score": round(urgency, 4),
                "priority": priority,
                "recommended_action": action,
                "estimated_questions_to_mastery": est_qs,
            })

        items.sort(key=lambda x: x["urgency_score"], reverse=True)
        return items
