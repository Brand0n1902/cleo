from datetime import UTC, date, datetime

from cleo.application.dashboard import MonthStats, fill_months, month_starts


def test_six_months_end_with_the_current_one() -> None:
    starts = month_starts(datetime(2026, 12, 4, 15, tzinfo=UTC), "America/Lima", 6)

    assert starts == [date(2026, m, 1) for m in range(7, 13)]


def test_months_cross_the_year() -> None:
    starts = month_starts(datetime(2027, 2, 10, tzinfo=UTC), "America/Lima", 4)

    assert starts == [date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1), date(2027, 2, 1)]


def test_current_month_is_the_companys_month() -> None:
    # 02:00 UTC on Dec 1 is still Nov 30 in Lima.
    starts = month_starts(datetime(2026, 12, 1, 2, tzinfo=UTC), "America/Lima", 2)

    assert starts == [date(2026, 10, 1), date(2026, 11, 1)]


def test_months_without_conversations_are_zero() -> None:
    stats = fill_months([date(2026, 11, 1), date(2026, 12, 1)], {"2026-12": (10, 2)})

    assert stats == [MonthStats("2026-11", 0, 0), MonthStats("2026-12", 10, 2)]
    assert stats[1].resolved_by_cleo == 8
