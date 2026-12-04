"""Monthly conversation counts for a company's dashboard. Months are in the company's timezone."""

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class MonthStats:
    month: str  # "YYYY-MM"
    conversations: int
    escalated: int

    @property
    def resolved_by_cleo(self) -> int:
        return self.conversations - self.escalated


def month_starts(now: datetime, timezone: str, months: int) -> list[date]:
    """First day of each of the last `months` months, oldest first, ending with the current one."""
    local = now.astimezone(ZoneInfo(timezone))
    starts: list[date] = []
    year, month = local.year, local.month
    for _ in range(months):
        starts.append(date(year, month, 1))
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    return starts[::-1]


def fill_months(starts: list[date], counts: dict[str, tuple[int, int]]) -> list[MonthStats]:
    """One entry per month, with zeros where the company had no conversations."""
    stats: list[MonthStats] = []
    for start in starts:
        key = start.strftime("%Y-%m")
        conversations, escalated = counts.get(key, (0, 0))
        stats.append(MonthStats(key, conversations, escalated))
    return stats
