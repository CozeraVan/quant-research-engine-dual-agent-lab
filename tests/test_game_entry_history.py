from __future__ import annotations

import re
from pathlib import Path


TEMPLATE = Path("src/quant_research_engine/game/templates/game.html").read_text(encoding="utf-8")


def test_entry_has_visible_settings_and_short_rules():
    assert 'id="entry-title">我不是股神</h1>' in TEMPLATE
    assert 'id="opt-bars"' in TEMPLATE and 'id="opt-cash"' in TEMPLATE
    match = re.search(r'<p id="entry-rules">(.*?)</p>', TEMPLATE, re.S)
    assert match is not None
    assert 0 < len(match.group(1).strip()) <= 200


def test_finished_games_are_cached_compactly_and_deduped():
    assert "qre_game_history_v1" in TEMPLATE
    assert "function saveFinishedState(" in TEMPLATE
    assert "function renderGameHistory(" in TEMPLATE
    assert ".slice(0, 50)" in TEMPLATE
    assert "record.id" in TEMPLATE
    assert "trade_count" in TEMPLATE
    assert "saveFinishedState(next);" in TEMPLATE


def test_player_can_return_to_entry_and_history():
    assert 'id="btn-home"' in TEMPLATE
    assert 'id="game-history"' in TEMPLATE
    assert "function showEntry(" in TEMPLATE
