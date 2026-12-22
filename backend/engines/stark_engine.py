"""ENGINE 01: STARK — Student Knowledge Prediction Engine.

Model transparency:
- Core mastery estimator: Analytical Bayesian Knowledge Tracing (BKT), a
  well-established statistical hidden Markov model with parameters
  (p_L0, p_T, p_G, p_S) configured per concept.
- Secondary predictor: Scikit-learn LogisticRegression trained ONLY on the
  synthetic historical student response logs in the local SQLite database
  (used as an interpretable comparison probability and feature-weight readout,
  NOT claimed to be validated on real-world student populations).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression


def clamp_prob(value: float, eps: float = 0.01) -> float:
    return float(max(eps, min(1.0 - eps, value)))


def binary_entropy(p: float) -> float:
    """Shannon binary entropy H(p) in bits, range [0, 1]."""
    p = clamp_prob(p, 1e-9)
    return float(-(p * math.log2(p) + (1.0 - p) * math.log2(1.0 - p)))


def difficulty_to_offset(difficulty_value: float) -> float:
    """Maps question difficulty [1=easy, 2=medium, 3=hard] to a log-odds offset."""
    # easy (~1.0) -> +0.85 boost, medium (~2.0) -> 0.0, hard (~3.0) -> -0.85 penalty
    return float((2.0 - difficulty_value) * 0.85)


def sigmoid(z: float) -> float:
    z = max(-20.0, min(20.0, z))
    return float(1.0 / (1.0 + math.exp(-z)))


def logit(p: float) -> float:
    p = clamp_prob(p, 1e-4)
    return float(math.log(p / (1.0 - p)))


@dataclass
class BKTParams:
    p_l0: float = 0.35  # Prior probability of knowing the concept
    p_t: float = 0.14   # Transition probability (learning rate per opportunity)
    p_g: float = 0.22   # Guess probability (correct despite not knowing)
    p_s: float = 0.10   # Slip probability (wrong despite knowing)


@dataclass
class StarkUpdateResult:
    engine: str
    model_type: str
    concept_id: int
    concept_name: str
    is_correct: bool
    mastery_before: float
    mastery_posterior: float
    mastery_after: float
    mastery_delta: float
    uncertainty_before: float
    uncertainty_after: float
    predicted_p_correct_bkt: float
    predicted_p_correct_logreg: Optional[float]
    bkt_params: Dict[str, float]
    status_label: str
    explanation: str

    def to_dict(self) -> Dict:
        return asdict(self)


class StarkEngine:
    """STARK predicts and updates concept-level student knowledge using BKT."""

    ENGINE_NAME = "STARK"
    PRIMARY_MODEL = "Bayesian Knowledge Tracing (BKT) — Analytical HMM"
    SECONDARY_MODEL = "LogisticRegression (scikit-learn, trained on synthetic logs)"

    def __init__(self) -> None:
        self._lr_model: Optional[LogisticRegression] = None
        self._lr_metrics: Dict[str, object] = {
            "trained": False,
            "sample_count": 0,
            "note": "Not yet fit on historical synthetic logs.",
        }

    def predict_correctness(
        self,
        mastery_prob: float,
        bkt_params: BKTParams,
        difficulty_value: float = 2.0,
    ) -> float:
        """Difficulty-adjusted BKT correctness prediction P(y=1 | L, q)."""
        p_l = clamp_prob(mastery_prob)
        adj = self.difficulty_params(bkt_params, difficulty_value)
        probability = p_l * (1.0 - adj.p_s) + (1.0 - p_l) * adj.p_g
        return round(clamp_prob(probability, 0.001), 4)

    @staticmethod
    def difficulty_params(params: BKTParams, difficulty_value: float) -> BKTParams:
        shift = (difficulty_value - 2.0) * 0.03
        return BKTParams(params.p_l0, params.p_t,
                         clamp_prob(params.p_g - shift, 0.05),
                         clamp_prob(params.p_s + shift, 0.04))

    def bkt_posterior(
        self,
        mastery_prob: float,
        is_correct: bool,
        bkt_params: BKTParams,
    ) -> float:
        """Compute Bayesian posterior P(L_t | y_t) before the learning transition."""
        p_l = clamp_prob(mastery_prob, 0.005)
        p_s = clamp_prob(bkt_params.p_s, 0.01)
        p_g = clamp_prob(bkt_params.p_g, 0.01)

        if is_correct:
            num = p_l * (1.0 - p_s)
            den = num + (1.0 - p_l) * p_g
        else:
            num = p_l * p_s
            den = num + (1.0 - p_l) * (1.0 - p_g)

        return clamp_prob(num / max(den, 1e-9), 0.01)

    def compute_uncertainty(self, mastery_prob: float, attempts_count: int) -> float:
        """Epistemic uncertainty combining binary entropy with low-evidence bonus."""
        h = binary_entropy(mastery_prob)
        evidence_factor = 1.0 / (1.0 + 0.08 * max(0, attempts_count))
        # Blend Shannon entropy (75%) with low-data uncertainty (25%)
        return round(float(min(1.0, 0.75 * h + 0.25 * evidence_factor)), 4)

    def learning_state_key(
        self,
        mastery_prob: float,
        attempts_count: int = 1,
        remediation_active: bool = False,
    ) -> str:
        """Return canonical concept learning state key."""
        if attempts_count <= 0:
            return "not_assessed"
        if remediation_active:
            return "remediation"
        if mastery_prob >= 0.80:
            return "mastered"
        if mastery_prob >= 0.50:
            return "developing"
        return "learning"

    def classify_mastery(
        self,
        mastery_prob: float,
        attempts_count: int = 1,
        remediation_active: bool = False,
    ) -> str:
        state = self.learning_state_key(mastery_prob, attempts_count, remediation_active)
        labels = {
            "not_assessed": "Not Assessed",
            "remediation": "Remediation",
            "mastered": "Mastered",
            "developing": "Developing",
            "learning": "Learning",
        }
        return labels[state]

    def fit_synthetic_predictor(self, response_rows: List[Dict]) -> Dict[str, object]:
        """Train an interpretable scikit-learn LogisticRegression on historical logs."""
        if len(response_rows) < 25:
            self._lr_model = None
            self._lr_metrics = {
                "trained": False,
                "sample_count": len(response_rows),
                "note": "Insufficient synthetic response logs to fit LogisticRegression.",
            }
            return self._lr_metrics

        df = pd.DataFrame(response_rows)
        features = df[["mastery_before", "difficulty_value", "prior_attempts"]].astype(float)
        target = df["is_correct"].astype(int)

        if target.nunique() < 2:
            self._lr_model = None
            self._lr_metrics = {
                "trained": False,
                "sample_count": len(df),
                "note": "Target lacks both correct and incorrect classes.",
            }
            return self._lr_metrics

        model = LogisticRegression(C=1.0, max_iter=500)
        model.fit(features.values, target.values)
        self._lr_model = model

        coefs = {
            "mastery_before": round(float(model.coef_[0][0]), 4),
            "difficulty_value": round(float(model.coef_[0][1]), 4),
            "prior_attempts": round(float(model.coef_[0][2]), 4),
            "intercept": round(float(model.intercept_[0]), 4),
        }
        train_acc = float(model.score(features.values, target.values))
        self._lr_metrics = {
            "trained": True,
            "sample_count": int(len(df)),
            "in_sample_fit_rate": round(train_acc, 4),
            "coefficients": coefs,
            "disclaimer": (
                "Illustrative in-sample fit on synthetic demonstration logs; "
                "not a real-world validated accuracy metric."
            ),
        }
        return self._lr_metrics

    def get_model_metadata(self) -> Dict[str, object]:
        return {
            "engine": self.ENGINE_NAME,
            "primary_model": self.PRIMARY_MODEL,
            "secondary_model": self.SECONDARY_MODEL,
            "logreg_status": self._lr_metrics,
        }

    def predict_logreg(
        self,
        mastery_before: float,
        difficulty_value: float,
        prior_attempts: int,
    ) -> Optional[float]:
        if self._lr_model is None:
            return None
        x = np.array([[float(mastery_before), float(difficulty_value), float(prior_attempts)]])
        prob = float(self._lr_model.predict_proba(x)[0][1])
        return round(clamp_prob(prob, 0.02), 4)

    def update_mastery(
        self,
        concept_id: int,
        concept_name: str,
        mastery_before: float,
        attempts_count: int,
        is_correct: bool,
        difficulty_value: float,
        bkt_params: BKTParams,
    ) -> StarkUpdateResult:
        """Run a full BKT update step given a student's response."""
        p_correct_bkt = self.predict_correctness(mastery_before, bkt_params, difficulty_value)
        p_correct_lr = self.predict_logreg(mastery_before, difficulty_value, attempts_count)
        unc_before = self.compute_uncertainty(mastery_before, attempts_count)

        # Analytical Bayesian update with subtle difficulty sensitivity on guess/slip
        adj_params = self.difficulty_params(bkt_params, difficulty_value)

        posterior = self.bkt_posterior(mastery_before, is_correct, adj_params)
        # Apply BKT learning transition
        mastery_after = clamp_prob(posterior + (1.0 - posterior) * adj_params.p_t, 0.02)
        unc_after = self.compute_uncertainty(mastery_after, attempts_count + 1)

        delta = mastery_after - mastery_before
        label = self.classify_mastery(
            mastery_after,
            attempts_count=attempts_count + 1,
            remediation_active=not is_correct,
        )

        direction = "increased" if delta >= 0 else "decreased"
        if attempts_count == 0:
            explanation = (
                f"STARK recorded your first assessed response ({'correct' if is_correct else 'incorrect'}) on "
                f"{concept_name} (difficulty {difficulty_value:.1f}/3). "
                f"Using internal BKT prior P(L₀)={adj_params.p_l0:.2f} "
                f"(P(G)={adj_params.p_g:.2f}, P(S)={adj_params.p_s:.2f}, P(T)={adj_params.p_t:.2f}), "
                f"demonstrated mastery is now initialized at {mastery_after*100:.1f}%, "
                f"with uncertainty {unc_after:.2f}."
            )
        else:
            explanation = (
                f"STARK observed a {'correct' if is_correct else 'incorrect'} response on "
                f"{concept_name} (difficulty {difficulty_value:.1f}/3). "
                f"Using BKT (P(G)={adj_params.p_g:.2f}, P(S)={adj_params.p_s:.2f}, P(T)={adj_params.p_t:.2f}), "
                f"estimated mastery {direction} from {mastery_before*100:.1f}% to {mastery_after*100:.1f}% "
                f"({delta*100:+.1f} pts), moving uncertainty from {unc_before:.2f} to {unc_after:.2f}."
            )

        return StarkUpdateResult(
            engine=self.ENGINE_NAME,
            model_type=self.PRIMARY_MODEL,
            concept_id=concept_id,
            concept_name=concept_name,
            is_correct=is_correct,
            mastery_before=round(mastery_before, 4),
            mastery_posterior=round(posterior, 4),
            mastery_after=round(mastery_after, 4),
            mastery_delta=round(delta, 4),
            uncertainty_before=unc_before,
            uncertainty_after=unc_after,
            predicted_p_correct_bkt=p_correct_bkt,
            predicted_p_correct_logreg=p_correct_lr,
            bkt_params={
                "p_l0": round(adj_params.p_l0, 3),
                "p_t": round(adj_params.p_t, 3),
                "p_g": round(adj_params.p_g, 3),
                "p_s": round(adj_params.p_s, 3),
            },
            status_label=label,
            explanation=explanation,
        )

    def summarize_profile(self, mastery_rows: List[Dict]) -> Dict[str, object]:
        """Aggregate student mastery profile strictly across assessed concepts.

        Unassessed concepts (attempts_count == 0) retain internal BKT priors for
        model initialization, but are NEVER averaged into displayed mastery.
        """
        state_counts = {
            "not_assessed": 0,
            "learning": 0,
            "remediation": 0,
            "developing": 0,
            "mastered": 0,
        }
        for row in mastery_rows:
            attempts = int(row.get("attempts_count", 0))
            rem = bool(row.get("remediation_active", 0))
            key = row.get("learning_state") or self.learning_state_key(float(row.get("mastery_prob", 0.0)), attempts, rem)
            state_counts[key] = state_counts.get(key, 0) + 1

        assessed_rows = [r for r in mastery_rows if int(r.get("attempts_count", 0)) > 0]
        if not assessed_rows:
            return {
                "overall_mastery": None,
                "average_uncertainty": 1.0,
                "predicted_readiness": None,
                "assessed_count": 0,
                "total_count": len(mastery_rows),
                "is_assessed": False,
                "state_counts": state_counts,
                "strong_concepts": [],
                "weak_concepts": [],
                "high_uncertainty_concepts": [],
            }

        df = pd.DataFrame(assessed_rows)
        overall = float(df["mastery_prob"].mean())
        avg_unc = float(df["uncertainty"].mean())
        readiness = float(df["predicted_p_correct"].mean()) if "predicted_p_correct" in df else overall

        strong = sorted(assessed_rows, key=lambda row: row["mastery_prob"], reverse=True)[:5]
        weak = sorted(assessed_rows, key=lambda row: row["mastery_prob"], reverse=False)[:5]
        uncertain = sorted(assessed_rows, key=lambda row: row["uncertainty"], reverse=True)[:5]

        return {
            "overall_mastery": round(overall, 4),
            "average_uncertainty": round(avg_unc, 4),
            "predicted_readiness": round(readiness, 4),
            "assessed_count": len(assessed_rows),
            "total_count": len(mastery_rows),
            "is_assessed": True,
            "state_counts": state_counts,
            "strong_concepts": strong,
            "weak_concepts": weak,
            "high_uncertainty_concepts": uncertain,
        }
