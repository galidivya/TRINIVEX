"""ENGINE 02: LOKI — Misconception Detection Engine.

Model transparency:
- Uses deterministic, explainable distractor-to-misconception rule mapping
  stored in SQLite question metadata combined with frequency-based pattern
  fingerprinting (recurring mistake analysis).
- Clearly labeled as rule-based diagnostic inference rather than a neural
  or black-box LLM classifier.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional


@dataclass
class LokiAnalysisResult:
    engine: str
    model_type: str
    misconception_detected: bool
    is_recurring: bool
    prior_occurrences: int
    severity: str
    misconception_id: Optional[int]
    misconception_code: Optional[str]
    title: Optional[str]
    category: Optional[str]
    why_selected: str
    corrective_tip: str
    recommended_question_ids: List[int]
    confidence_label: str

    def to_dict(self) -> Dict:
        return asdict(self)


class LokiEngine:
    """LOKI maps incorrect distractor choices to conceptual misconceptions."""

    ENGINE_NAME = "LOKI"
    MODEL_TYPE = "Rule-Based Distractor Mapping & Pattern Fingerprinting"

    def analyze_response(
        self,
        is_correct: bool,
        selected_option: str,
        correct_option: str,
        distractor_map: Dict[str, str],
        misconception_lookup: Dict[str, Dict],
        prior_occurrences_by_code: Dict[str, int],
        concept_questions: List[Dict],
        current_question_id: int,
    ) -> LokiAnalysisResult:
        """Inspect a submitted answer and explain any conceptual misconception."""
        if is_correct:
            return LokiAnalysisResult(
                engine=self.ENGINE_NAME,
                model_type=self.MODEL_TYPE,
                misconception_detected=False,
                is_recurring=False,
                prior_occurrences=0,
                severity="none",
                misconception_id=None,
                misconception_code=None,
                title=None,
                category=None,
                why_selected=(
                    f"Option {selected_option} matches the target concept model. "
                    "No misconception trigger detected for this response."
                ),
                corrective_tip="Continue advancing to higher-information or harder items.",
                recommended_question_ids=[],
                confidence_label="Exact Match",
            )

        misc_code = distractor_map.get(selected_option)
        misc = misconception_lookup.get(misc_code) if misc_code else None

        # Recommend corrective practice questions from same concept (excluding current)
        corrective_ids = [
            int(q["id"])
            for q in concept_questions
            if int(q["id"]) != int(current_question_id)
        ]
        # Foundational practice is easy only; STRANGE governs the actual delivery.
        corrective_sorted = sorted(
            [q for q in concept_questions if int(q["id"]) in corrective_ids and q.get("difficulty") == "easy"],
            key=lambda q: float(q.get("difficulty_value", 1.0)),
        )
        recommended_ids = [int(q["id"]) for q in corrective_sorted[:3]]

        if not misc:
            return LokiAnalysisResult(
                engine=self.ENGINE_NAME,
                model_type=self.MODEL_TYPE,
                misconception_detected=False,
                is_recurring=False,
                prior_occurrences=0,
                severity="low",
                misconception_id=None,
                misconception_code=None,
                title="Unmapped Incorrect Choice",
                category="General Error",
                why_selected=(
                    f"Option {selected_option} differs from correct option {correct_option}, "
                    "but no predefined distractor misconception rule matched this option."
                ),
                corrective_tip="Review the worked explanation carefully and attempt a guided follow-up.",
                recommended_question_ids=recommended_ids,
                confidence_label="Rule Fallback",
            )

        prior_count = int(prior_occurrences_by_code.get(misc_code, 0))
        new_count = prior_count + 1
        is_recurring = new_count >= 2

        base_sev = float(misc.get("severity_base", 0.7))
        score = min(1.0, base_sev + 0.12 * (new_count - 1))
        if score >= 0.85 or new_count >= 3:
            severity = "critical"
        elif score >= 0.70 or is_recurring:
            severity = "high"
        elif score >= 0.50:
            severity = "medium"
        else:
            severity = "low"

        recurring_note = (
            f" Recurring pattern alert: triggered {new_count} times in your history."
            if is_recurring
            else " First time this misconception signature appeared."
        )

        return LokiAnalysisResult(
            engine=self.ENGINE_NAME,
            model_type=self.MODEL_TYPE,
            misconception_detected=True,
            is_recurring=is_recurring,
            prior_occurrences=prior_count,
            severity=severity,
            misconception_id=int(misc["id"]),
            misconception_code=str(misc["code"]),
            title=str(misc["title"]),
            category=str(misc["category"]),
            why_selected=(
                f"Selecting option {selected_option} may indicate '{misc['title']}' "
                f"({misc['category']}). {misc['why_it_happens']}{recurring_note}"
            ),
            corrective_tip=str(misc["corrective_tip"]),
            recommended_question_ids=recommended_ids,
            confidence_label="Potential Misconception (Distractor Rule Match)",
        )

    def build_remediation_material(
        self,
        loki_result: LokiAnalysisResult,
        concept: Dict,
        question_explanation: str,
        prerequisite_name: Optional[str] = None,
        restart_difficulty: str = "easy",
        target_correct_to_exit: int = 2,
    ) -> Dict[str, object]:
        """Build structured foundational learning material for wrong-answer remediation."""
        concept_name = str(concept.get("name", "This Concept"))
        concept_desc = str(concept.get("description", ""))
        prereq_code = concept.get("prerequisite_code")

        if loki_result.misconception_detected:
            title = loki_result.title or f"Misconception in {concept_name}"
            category = loki_result.category or "Conceptual Gap"
            core_issue = loki_result.why_selected
            key_rule = loki_result.corrective_tip
        else:
            title = f"Foundational Review: {concept_name}"
            category = "Concept Reinforcement"
            core_issue = (
                f"Your answer differed from the expected model for {concept_name}. "
                "Let's reinforce the core foundation before trying an easier follow-up."
            )
            key_rule = loki_result.corrective_tip

        foundational_steps = [
            f"Re-read the core definition of {concept_name}: {concept_desc}",
            f"Check the specific rule: {key_rule}",
            f"Verify why the correct solution works: {question_explanation}",
            f"Complete {target_correct_to_exit} consecutive guided ({restart_difficulty}) questions to exit remediation.",
        ]
        if prereq_code and prerequisite_name:
            foundational_steps.insert(
                0,
                f"Prerequisite anchor ({prerequisite_name}): ensure this foundation is clear before advancing.",
            )

        return {
            "concept_id": int(concept["id"]),
            "concept_name": concept_name,
            "concept_description": concept_desc,
            "prerequisite_code": prereq_code,
            "prerequisite_name": prerequisite_name,
            "misconception_detected": loki_result.misconception_detected,
            "misconception_id": loki_result.misconception_id,
            "misconception_code": loki_result.misconception_code,
            "title": title,
            "category": category,
            "severity": loki_result.severity,
            "is_recurring": loki_result.is_recurring,
            "why_it_happens": core_issue,
            "corrective_tip": key_rule,
            "question_explanation": question_explanation,
            "foundational_steps": foundational_steps,
            "restart_difficulty": restart_difficulty,
            "remediation_target_correct": target_correct_to_exit,
            "recommended_question_ids": loki_result.recommended_question_ids,
        }

    def build_fingerprint(self, detected_rows: List[Dict]) -> Dict[str, object]:
        """Aggregate a student's misconception signature across concepts & categories."""
        if not detected_rows:
            return {
                "total_detections": 0,
                "active_unique": 0,
                "recurring_count": 0,
                "dominant_category": "None Detected",
                "category_distribution": [],
                "top_misconceptions": [],
            }

        by_category: Dict[str, int] = {}
        recurring = 0
        total = 0
        for row in detected_rows:
            occ = int(row.get("occurrences", 1))
            total += occ
            if occ >= 2:
                recurring += 1
            cat = str(row.get("category", "General"))
            by_category[cat] = by_category.get(cat, 0) + occ

        category_dist = [
            {"category": k, "count": v}
            for k, v in sorted(by_category.items(), key=lambda x: x[1], reverse=True)
        ]
        top_misc = sorted(
            detected_rows,
            key=lambda r: (int(r.get("occurrences", 1)), float(r.get("severity_base", 0.5))),
            reverse=True,
        )[:6]

        return {
            "total_detections": total,
            "active_unique": len([r for r in detected_rows if not r.get("resolved", 0)]),
            "recurring_count": recurring,
            "dominant_category": category_dist[0]["category"] if category_dist else "None",
            "category_distribution": category_dist,
            "top_misconceptions": top_misc,
        }
