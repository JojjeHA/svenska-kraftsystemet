
"""Independent timestamped cache for ENTSO-E data groups.

A valid snapshot is stored separately for each group. Re-reading
the same reporting timestamp never extends its cache lifetime.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta

CACHE_MAX_AGE = timedelta(minutes=60)


class EntsoeGroupCache:
    """Preserve verified data without mixing reporting timestamps."""

    def __init__(self) -> None:
        self._snapshots: dict[str, dict] = {}

    def resolve(
        self,
        group: str,
        values: dict,
        moment: datetime,
        now: datetime,
        *,
        valid: bool,
    ) -> dict | None:
        """Accept newer valid data or return an unexpired snapshot.

        Each result contains its own reporting timestamp and cache
        metadata. The caller must not combine different timestamps
        in derived calculations.
        """
        previous = self._snapshots.get(group)

        if valid and (
            previous is None or moment > previous["moment"]
        ):
            snapshot = {
                "values": deepcopy(values),
                "moment": moment,
                "verified_at": now,
            }
            self._snapshots[group] = snapshot
            return self._result(snapshot, now, cached=False)

        if previous is None:
            return None

        age = now - previous["verified_at"]
        if age < timedelta(0) or age >= CACHE_MAX_AGE:
            return None

        return self._result(previous, now, cached=True)

    @staticmethod
    def _result(
        snapshot: dict,
        now: datetime,
        *,
        cached: bool,
    ) -> dict:
        age = now - snapshot["verified_at"]

        return {
            "values": deepcopy(snapshot["values"]),
            "moment": snapshot["moment"],
            "using_cached_data": cached,
            "cache_age_minutes": (
                round(age.total_seconds() / 60, 1)
                if cached else 0.0
            ),
            "last_successful_update_utc": (
                snapshot["verified_at"].isoformat()
            ),
        }
