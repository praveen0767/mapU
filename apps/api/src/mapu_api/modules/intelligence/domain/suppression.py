"""Privacy-preserving minimum-cell, complementary, and differencing suppression rules.

Per Phase 1 analytics design (09-analytics-reporting-design.md), the provisional minimum
cell threshold is N=10 pending formal Privacy Owner approval.
"""

from dataclasses import dataclass
from typing import Literal

SuppressionReason = Literal[
    "below_minimum_cell_size",
    "complementary_suppression",
    "differencing_risk",
]

DEFAULT_PROVISIONAL_MIN_CELL_SIZE = 10
DEFAULT_POLICY_VERSION = "provisional-min10-v1"
DEFAULT_POLICY_STATUS = "provisional_pending_privacy_owner"


@dataclass(frozen=True)
class SuppressionPolicy:
    min_cell_size: int = DEFAULT_PROVISIONAL_MIN_CELL_SIZE
    policy_version: str = DEFAULT_POLICY_VERSION
    policy_status: str = DEFAULT_POLICY_STATUS
    complementary_suppression: bool = True

    def __post_init__(self) -> None:
        if self.min_cell_size < 1:
            raise ValueError("min_cell_size must be >= 1")


DEFAULT_POLICY = SuppressionPolicy()


@dataclass(frozen=True)
class SuppressedCell:
    key: str
    count: int | None
    suppressed: bool
    reason: SuppressionReason | None = None


def suppress_count(
    count: int,
    *,
    policy: SuppressionPolicy = DEFAULT_POLICY,
) -> tuple[int | None, bool, SuppressionReason | None]:
    """Suppress non-zero counts strictly below min_cell_size."""
    if 0 < count < policy.min_cell_size:
        return None, True, "below_minimum_cell_size"
    return count, False, None


def check_differencing_risk(
    *,
    full_scope_total: int,
    subset_total: int,
    policy: SuppressionPolicy = DEFAULT_POLICY,
) -> bool:
    """Return True if (full_scope_total - subset_total) exposes a small non-zero complement.

    Prevents overlapping queries (e.g. querying constituency total minus a filtered booth
    or date slice) from reconstructing a cell between 1 and min_cell_size - 1.
    """
    if subset_total == full_scope_total:
        return False
    complement = full_scope_total - subset_total
    return 0 < complement < policy.min_cell_size


def apply_partition_suppression(
    cells: list[tuple[str, int]],
    *,
    policy: SuppressionPolicy = DEFAULT_POLICY,
    force_suppress_reason: SuppressionReason | None = None,
) -> list[SuppressedCell]:
    """Apply primary and complementary suppression to an additive partition of counts.

    If force_suppress_reason is set (e.g. differencing_risk on an overlapping filter),
    all non-zero cells in the partition are suppressed together.
    If exactly one non-zero cell is primarily suppressed and complementary suppression is
    enabled, the smallest remaining non-zero cell is also suppressed to block subtraction
    from the partition total.
    """
    if force_suppress_reason is not None:
        return [
            SuppressedCell(
                key=key,
                count=None if count > 0 else 0,
                suppressed=count > 0,
                reason=force_suppress_reason if count > 0 else None,
            )
            for key, count in cells
        ]

    primary_suppressed: set[int] = {
        idx for idx, (_, count) in enumerate(cells) if 0 < count < policy.min_cell_size
    }
    complementary_suppressed: set[int] = set()

    if policy.complementary_suppression and len(primary_suppressed) == 1:
        candidates = [
            (count, idx)
            for idx, (_, count) in enumerate(cells)
            if idx not in primary_suppressed and count > 0
        ]
        if candidates:
            candidates.sort(key=lambda item: (item[0], cells[item[1]][0]))
            complementary_suppressed.add(candidates[0][1])

    result: list[SuppressedCell] = []
    for idx, (key, count) in enumerate(cells):
        if idx in primary_suppressed:
            result.append(
                SuppressedCell(
                    key=key,
                    count=None,
                    suppressed=True,
                    reason="below_minimum_cell_size",
                )
            )
        elif idx in complementary_suppressed:
            result.append(
                SuppressedCell(
                    key=key,
                    count=None,
                    suppressed=True,
                    reason="complementary_suppression",
                )
            )
        else:
            result.append(SuppressedCell(key=key, count=count, suppressed=False, reason=None))
    return result
