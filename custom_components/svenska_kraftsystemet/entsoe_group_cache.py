
"""Independent timestamped cache for ENTSO-E data groups.

Separate measurement age from verification age and preserve valid
snapshots during temporary API interruptions.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta

CACHE_MAX_AGE = timedelta(minutes=60)
DATA_MAX_AGE = timedelta(hours=6)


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
        """Accept valid data or return an unexpired cached snapshot.

        Repeated valid measurements may renew the verification time,
        but never the original reporting timestamp.

        Older measurements cannot replace newer verified snapshots.
        Both cache age and absolute measurement age are limited.
        """
        previous = self._snapshots.get(group)
        data_age = now - moment

        if (
            valid
            and timedelta(0) <= data_age <= DATA_MAX_AGE
            and (
                previous is None
                or moment >= previous["moment"]
            )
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

        cache_age = now - previous["verified_at"]
        data_age = now - previous["moment"]

        if (
            cache_age < timedelta(0)
            or cache_age >= CACHE_MAX_AGE
            or data_age < timedelta(0)
            or data_age > DATA_MAX_AGE
        ):
            return None

        return self._result(previous, now, cached=True)

    @staticmethod
    def _result(
        snapshot: dict,
        now: datetime,
        *,
        cached: bool,
    ) -> dict:
        cache_age = now - snapshot["verified_at"]
        data_age = now - snapshot["moment"]

        return {
            "values": deepcopy(snapshot["values"]),
            "moment": snapshot["moment"],
            "using_cached_data": cached,
            "cache_age_minutes": (
                round(cache_age.total_seconds() / 60, 1)
                if cached else 0.0
            ),
            "data_age_minutes": round(
                data_age.total_seconds() / 60, 1
            ),
            "last_successful_update_utc": (
                snapshot["verified_at"].isoformat()
            ),
        }
