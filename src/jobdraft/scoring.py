"""Composite score arithmetic.

The model never sees the weights and never emits a total. Python combines its
per-dimension scores here, so weights can be retuned and the threshold stays
meaningful without re-scoring anything.

Unknown dimensions are *not* zero. A forwarded posting that never states a
location would otherwise rank below every board posting purely for being
informal. Instead the unknown dimension's weight is redistributed across the
dimensions that could be assessed, and the result is flagged `partial_data`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from .constants import DIMENSIONS

#: Below this share of the rubric's weight, a composite says more about what the
#: posting omitted than about the candidate. Such scores stay as they are — the
#: redistribution rule is deliberate — but they rank below fully-assessed jobs
#: and are labelled, so a one-dimension 90 cannot masquerade as a strong match.
MIN_TRUSTED_COVERAGE = 0.5


@dataclass(slots=True, frozen=True)
class Composite:
    value: float | None
    partial_data: bool
    assessed: tuple[str, ...] = ()
    unknown: tuple[str, ...] = ()
    effective_weights: dict[str, float] = field(default_factory=dict)
    #: Share of the rubric's total weight that could actually be assessed.
    coverage: float = 0.0

    @property
    def rounded(self) -> float | None:
        return None if self.value is None else round(self.value, 1)

    @property
    def trusted(self) -> bool:
        return self.coverage >= MIN_TRUSTED_COVERAGE


def compute(
    scores: Mapping[str, float | None],
    weights: Mapping[str, float],
) -> Composite:
    """Weighted mean over the dimensions the model could actually assess.

    Returns `value=None` when nothing could be assessed — the caller should
    treat that as `needs_review` rather than as a score of zero.
    """
    assessed = [
        dimension
        for dimension in DIMENSIONS
        if scores.get(dimension) is not None and weights.get(dimension, 0) > 0
    ]
    unknown = tuple(dimension for dimension in DIMENSIONS if dimension not in assessed)

    total_weight = sum(weights[dimension] for dimension in assessed)
    if not assessed or total_weight <= 0:
        return Composite(None, True, (), tuple(DIMENSIONS), {}, 0.0)

    effective = {
        dimension: weights[dimension] / total_weight for dimension in assessed
    }
    value = sum(float(scores[dimension]) * effective[dimension] for dimension in assessed)  # type: ignore[arg-type]
    whole = sum(weights.get(dimension, 0.0) for dimension in DIMENSIONS) or 1.0
    return Composite(
        value=max(0.0, min(100.0, value)),
        partial_data=bool(unknown),
        assessed=tuple(assessed),
        unknown=unknown,
        effective_weights=effective,
        coverage=total_weight / whole,
    )
