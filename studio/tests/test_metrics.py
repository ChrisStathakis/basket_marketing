from types import SimpleNamespace

import pytest

from analytics.services.metrics import (
    ppp, ppp_diff, positional_share, safe_float, team_record,
)


def test_safe_float_and_missing_values():
    assert safe_float("1.25") == 1.25
    assert safe_float("") is None
    assert safe_float(None) is None
    assert safe_float("bad") is None


def test_ppp_definitions():
    assert ppp(112.92) == 1.1292
    assert ppp_diff(112.92, 114.78) == pytest.approx(-0.0186)
    assert ppp_diff(None, 100) is None


def test_positional_share_uses_three_position_denominator():
    share = positional_share(0.5481, 0.3037, 0.2773)
    assert round(share["guard"], 4) == pytest.approx(0.4854)
    assert round(share["guard"] + share["forward"] + share["center"], 6) == 1.0


def test_team_record_from_team_games():
    rows = [
        SimpleNamespace(points=89, allowed_points=77),
        SimpleNamespace(points=70, allowed_points=80),
        SimpleNamespace(points=None, allowed_points=None),
    ]
    assert team_record(rows) == {"games": 2, "wins": 1, "losses": 1}
