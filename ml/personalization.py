"""Personalization Matrix & Real-Time Adaptive Difficulty Engine (IRT/Elo-inspired)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

DIFFICULTY_LEVELS = ("mudah", "sedang", "sulit")
LEVEL_TO_INT = {"mudah": 0, "sedang": 1, "sulit": 2}
INT_TO_LEVEL = {0: "mudah", 1: "sedang", 2: "sulit"}

# Item difficulty beta parameters on the logit/ability scale [-2.5, +2.5]
LEVEL_BETA = {
    "mudah": -0.95,
    "sedang": 0.05,
    "sulit": 1.05,
}

# Bloom cognitive weights for matrix mastery score
BLOOM_WEIGHTS = {
    "C1-Mengingat": 1.0,
    "C2-Memahami": 1.15,
    "C3-Menerapkan": 1.3,
    "C4-Menganalisis": 1.45,
}

# Squad mascot mapping per difficulty
LEVEL_MASCOT = {
    "mudah": {"name": "Mili", "color": "#8BE04E", "label": "Mudah", "badge": "Santai"},
    "sedang": {"name": "Bimo", "color": "#FACC15", "label": "Sedang", "badge": "Fokus"},
    "sulit": {"name": "Roka", "color": "#F96320", "label": "Sulit", "badge": "Tantangan"},
}


@dataclass
class MatrixState:
    ability_theta: float = 0.0
    mastery_score: float = 0.25
    attempts: int = 0
    correct_count: int = 0
    streak: int = 0
    easy_attempts: int = 0
    easy_correct: int = 0
    medium_attempts: int = 0
    medium_correct: int = 0
    hard_attempts: int = 0
    hard_correct: int = 0
    current_difficulty: str = "sedang"
    avg_f1: float = 0.0
    avg_response_ms: float = 0.0


def sigmoid(x: float) -> float:
    x = max(-10.0, min(10.0, x))
    return 1.0 / (1.0 + math.exp(-x))


def expected_success(theta: float, beta: float, discrimination: float = 1.25) -> float:
    """2PL-inspired Item Response Theory expected probability of a correct answer."""
    return sigmoid(discrimination * (theta - beta))


def recommended_difficulty(
    theta: float,
    streak: int = 0,
    last_score: float | None = None,
    attempts: int = 0,
) -> str:
    """Choose next target difficulty using ability theta + streak momentum."""
    # Cold start: begin at 'mudah' so users build confidence, then ramp quickly
    if attempts == 0:
        return "mudah"
    if attempts == 1 and last_score is not None:
        return "sedang" if last_score >= 0.65 else "mudah"

    # Streak adjustment provides responsive real-time adaptation
    effective_theta = theta
    if streak >= 3:
        effective_theta += 0.35
    elif streak >= 2:
        effective_theta += 0.18
    elif streak <= -2:
        effective_theta -= 0.35
    elif streak == -1:
        effective_theta -= 0.12

    if effective_theta < -0.35:
        return "mudah"
    if effective_theta < 0.55:
        return "sedang"
    return "sulit"


def update_matrix_state(
    state: dict[str, Any] | None,
    question_difficulty: str,
    score_f1: float,
    is_correct: bool,
    bloom_level: str = "C1-Mengingat",
    response_time_ms: int = 8000,
    is_hint_used: bool = False,
) -> dict[str, Any]:
    """
    Update a user's Personalization Matrix row for a topic in real time.

    Uses an adaptive Elo/IRT hybrid update rule:
      p_hat = sigmoid(a * (theta - beta_q))
      theta_new = theta + K * (y_eff - p_hat)
    where y_eff blends binary correctness and continuous Token-F1 semantic score,
    slightly penalized when a hint is used and slightly boosted for fast mastery.
    """
    s = MatrixState(
        ability_theta=float(state["ability_theta"]) if state else -0.45,
        mastery_score=float(state["mastery_score"]) if state else 0.15,
        attempts=int(state["attempts"]) if state else 0,
        correct_count=int(state["correct_count"]) if state else 0,
        streak=int(state["streak"]) if state else 0,
        easy_attempts=int(state["easy_attempts"]) if state else 0,
        easy_correct=int(state["easy_correct"]) if state else 0,
        medium_attempts=int(state["medium_attempts"]) if state else 0,
        medium_correct=int(state["medium_correct"]) if state else 0,
        hard_attempts=int(state["hard_attempts"]) if state else 0,
        hard_correct=int(state["hard_correct"]) if state else 0,
        current_difficulty=str(state["current_difficulty"]) if state else "mudah",
        avg_f1=float(state["avg_f1"]) if state else 0.0,
        avg_response_ms=float(state["avg_response_ms"]) if state else 0.0,
    )

    prev_difficulty = s.current_difficulty
    prev_theta = s.ability_theta

    diff = question_difficulty if question_difficulty in LEVEL_BETA else "sedang"
    beta = LEVEL_BETA[diff]
    p_hat = expected_success(s.ability_theta, beta)

    # Effective observed performance y_eff in [0, 1]
    y_eff = 0.55 * (1.0 if is_correct else 0.0) + 0.45 * max(0.0, min(1.0, score_f1))
    if is_hint_used:
        y_eff *= 0.85

    # Speed factor (gentle bonus/penalty only for non-zero timings)
    if 1500 <= response_time_ms <= 12000 and is_correct:
        y_eff = min(1.0, y_eff + 0.04)

    # Dynamic learning rate K (decays gently as observations accumulate, stays responsive)
    bloom_w = BLOOM_WEIGHTS.get(bloom_level, 1.0)
    k_rate = max(0.28, 0.62 / math.sqrt(1.0 + 0.15 * s.attempts)) * (0.9 + 0.15 * bloom_w)

    theta_new = max(-2.2, min(2.2, s.ability_theta + k_rate * (y_eff - p_hat)))

    # Update counters
    s.attempts += 1
    if is_correct:
        s.correct_count += 1
        s.streak = s.streak + 1 if s.streak >= 0 else 1
    else:
        s.streak = s.streak - 1 if s.streak <= 0 else -1

    if diff == "mudah":
        s.easy_attempts += 1
        if is_correct:
            s.easy_correct += 1
    elif diff == "sedang":
        s.medium_attempts += 1
        if is_correct:
            s.medium_correct += 1
    else:
        s.hard_attempts += 1
        if is_correct:
            s.hard_correct += 1

    # Running averages
    s.avg_f1 = ((s.avg_f1 * (s.attempts - 1)) + score_f1) / s.attempts
    s.avg_response_ms = (
        ((s.avg_response_ms * (s.attempts - 1)) + response_time_ms) / s.attempts
        if response_time_ms > 0
        else s.avg_response_ms
    )

    # Compute overall mastery score (0..100%) blending theta sigmoid & weighted accuracy
    acc = s.correct_count / max(1, s.attempts)
    theta_norm = sigmoid(1.35 * theta_new)
    level_coverage = (
        (0.25 if s.easy_attempts > 0 else 0.0)
        + (0.35 if s.medium_attempts > 0 else 0.0)
        + (0.40 if s.hard_attempts > 0 else 0.0)
    )
    confidence = min(1.0, s.attempts / 5.0)
    mastery = (0.50 * theta_norm + 0.35 * acc + 0.15 * level_coverage) * (0.45 + 0.55 * confidence)
    s.mastery_score = round(max(0.0, min(1.0, mastery)), 4)
    s.ability_theta = round(theta_new, 4)

    next_diff = recommended_difficulty(
        theta=s.ability_theta,
        streak=s.streak,
        last_score=score_f1 if is_correct else min(score_f1, 0.45),
        attempts=s.attempts,
    )
    s.current_difficulty = next_diff

    # Human-readable adaptation explanation in Indonesian
    delta_theta = s.ability_theta - prev_theta
    if next_diff != prev_difficulty:
        if LEVEL_TO_INT[next_diff] > LEVEL_TO_INT[prev_difficulty]:
            reason = (
                f"Hebat! Level naik dari **{prev_difficulty.title()}** → **{next_diff.title()}** "
                f"(skor kemampuan θ: {prev_theta:+.2f} → {s.ability_theta:+.2f})."
            )
        else:
            reason = (
                f"Santai dulu! Noet menyesuaikan level dari **{prev_difficulty.title()}** → "
                f"**{next_diff.title()}** supaya fondasimu makin kuat "
                f"(θ: {prev_theta:+.2f} → {s.ability_theta:+.2f})."
            )
    else:
        direction = "meningkat" if delta_theta >= 0 else "terkalibrasi"
        reason = (
            f"Level tetap di **{next_diff.title()}** sementara kemampuanmu {direction} "
            f"(θ: {prev_theta:+.2f} → {s.ability_theta:+.2f}, streak: {s.streak:+d})."
        )

    return {
        "ability_theta": s.ability_theta,
        "mastery_score": s.mastery_score,
        "attempts": s.attempts,
        "correct_count": s.correct_count,
        "streak": s.streak,
        "easy_attempts": s.easy_attempts,
        "easy_correct": s.easy_correct,
        "medium_attempts": s.medium_attempts,
        "medium_correct": s.medium_correct,
        "hard_attempts": s.hard_attempts,
        "hard_correct": s.hard_correct,
        "current_difficulty": s.current_difficulty,
        "avg_f1": round(s.avg_f1, 4),
        "avg_response_ms": round(s.avg_response_ms, 1),
        "previous_difficulty": prev_difficulty,
        "delta_theta": round(delta_theta, 4),
        "expected_prob": round(p_hat, 4),
        "adaptation_reason": reason,
        "mascot": LEVEL_MASCOT[next_diff],
    }


def classify_mastery_label(mastery_score: float, attempts: int) -> str:
    if attempts == 0:
        return "Belum Mulai"
    if mastery_score >= 0.80:
        return "Mahir"
    if mastery_score >= 0.60:
        return "Berkembang Baik"
    if mastery_score >= 0.35:
        return "Sedang Belajar"
    return "Perlu Latihan"
