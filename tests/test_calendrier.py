from __future__ import annotations

from datetime import date

from pipeline.calendrier import est_finalise


def test_est_finalise() -> None:
    fin = date(2026, 10, 31)
    assert not est_finalise(fin, date(2026, 10, 31), 7)
    assert not est_finalise(fin, date(2026, 11, 7), 7)  # le délai court encore le 7e jour
    assert est_finalise(fin, date(2026, 11, 8), 7)
    assert est_finalise(fin, date(2026, 11, 1), 0)
