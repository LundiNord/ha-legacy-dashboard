"""Graphs of sensors that were unavailable for a while. Those gaps once turned the card into an error."""
import re

import pytest

EID = "sensor.uv_index"
CARDS = {
    "sensor": {"type": "sensor", "entity": EID, "graph": "line"},
    "history": {"type": "history-graph", "entities": [EID]},
    "tile": {"type": "tile", "entity": EID, "features": [{"type": "trend-graph"}]},
}


@pytest.fixture(params=sorted(CARDS))
def points(request, card, add_sensor):
    """points(history, state) -> the graph's points, or None when no line is drawn."""
    def draw(rows, state="0"):
        add_sensor(EID, state, "UV index", "UV", rows)
        out = card(CARDS[request.param])
        assert "UV index" in out
        lines = re.findall(r'<polyline points="([^"]*)"', out)
        if not any(lines):
            return None
        assert len(lines) == 1
        return [tuple(float(n) for n in p.split(",")) for p in lines[0].split()]
    return draw


def test_no_gap(points):
    assert len(points([(20, "1"), (10, "3")])) == 3  # two from the history and the state now


def test_gap_is_skipped(points):
    rows = [(22, "0"), (14, "unavailable"), (11, "unknown"), (8, "310.5"), (2, "0")]
    assert len(points(rows)) == 4


def test_starts_unavailable(points):
    assert len(points([(22, "unavailable"), (8, "3")])) == 2


def test_no_value_now(points):
    assert len(points([(22, "1"), (8, "3")], "unknown")) == 2


def test_values_that_cannot_be_drawn(points):
    got = points([(22, "nan"), (15, "inf"), (10, "2"), (8, "3")])
    assert len(got) == 3  # float("nan") would have parsed too


@pytest.mark.parametrize("rows", [[], [(22, "unavailable")]])
def test_never_had_a_value(points, rows):
    assert points(rows, "unavailable") is None
