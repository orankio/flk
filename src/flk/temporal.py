"""Retention, protention and the two measures. A functional model; it claims nothing about phenomenal experience."""
from __future__ import annotations

from .claims import content

DAY = 86400.0


def retention(elapsed: float, half_life: float = 7 * DAY) -> float:
    """Weight kept by an event after `elapsed` seconds: 2 ** (-elapsed / half_life)."""
    return 2.0 ** (-max(0.0, elapsed) / half_life)


def biographical_density(records, now: float, half_life: float = 7 * DAY, threshold: float = 1.0) -> float:
    """Sum of retention over the distinct events the agent lived."""
    latest: dict[str, float] = {}
    for r in records:
        if r.status == "live" and r.degree >= threshold and r.origin == "observed":
            latest[r.event] = max(latest.get(r.event, r.at), r.at)
    return sum(retention(now - at, half_life) for at in latest.values())


def surprise(expected: str, happened: str) -> float:
    """0 when what arrived holds everything expected, 1 when it holds none of it (lexical)."""
    wanted = content(expected)
    return 1.0 - len(wanted & content(happened)) / len(wanted) if wanted else 0.0


def agreement(first: list[str], second: list[str]) -> float:
    if len(first) != len(second) or not first:
        raise ValueError("need two answer lists of the same length")
    return sum(a.strip().lower() == b.strip().lower() for a, b in zip(first, second)) / len(first)


def subject_continuity(own: list[str], own_again: list[str], swapped: list[str]) -> float:
    """Agreement between reruns with its own history, minus agreement with a swapped history."""
    return agreement(own, own_again) - agreement(own, swapped)
