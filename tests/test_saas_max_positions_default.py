from pathlib import Path


NEW_HTML = Path(__file__).resolve().parents[1] / "src/quant_research_engine/gui/saas/templates/new.html"


def test_new_strategy_defaults_to_unlimited_positions():
    source = NEW_HTML.read_text(encoding="utf-8")
    assert 'id="p-maxpos" value="0"' in source
    assert "max_positions: $('#p-maxpos').value.trim() === '' ? 0 : Number($('#p-maxpos').value)" in source
    assert "(g('#p-maxpos') || 0)" in source
