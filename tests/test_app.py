import json
import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


@pytest.fixture
def app(tmp_path):
    # Run a copy so the test never touches the real data/ folder.
    shutil.copy(APP, tmp_path / "app.py")
    return AppTest.from_file(str(tmp_path / "app.py"), default_timeout=60).run()


def click(at, label):
    next(b for b in at.button if b.label == label).click().run()
    assert not at.exception


def page_text(at):
    return " ".join(m.value for m in at.markdown)


def test_onboarding_walkthrough_ends_on_dashboard(app):
    assert "Enter your latest electricity bill" in page_text(app)
    click(app, "Save and continue")          # nothing entered
    assert app.warning
    app.number_input(key="ob_grid_electricity").set_value(1000.0)
    app.text_input(key="ob_month_1").set_value("2026-11")
    click(app, "Save and continue")
    assert "Add your fuel use" in page_text(app)
    assert app.text_input(key="ob_month_2").value == "2026-11"
    app.number_input(key="ob_lpg").set_value(50.0)
    click(app, "See my footprint")
    assert "footprint at a glance" in page_text(app)
    assert list(app.session_state.ledger.factor_key) == ["grid_electricity", "lpg"]


def test_skipping_everything_does_not_reach_an_empty_dashboard(app):
    click(app, "I don't have this – skip")
    assert "Add your fuel use" in page_text(app)
    click(app, "I don't have this – skip")
    assert app.warning and "footprint at a glance" not in page_text(app)


def test_demo_then_clear_restarts_onboarding(app):
    click(app, "Load demo")
    assert "You could save" in page_text(app)
    click(app, "📲 Share Summary")
    assert "Top saving:" in app.code[0].value
    click(app, "Clear data")
    click(app, "Yes, continue")
    assert "Enter your latest electricity bill" in page_text(app)


def test_new_user_never_sees_the_sample_company(app):
    app.number_input(key="ob_grid_electricity").set_value(1000.0)
    click(app, "Save and continue")
    click(app, "I don't have this – skip")
    assert "footprint at a glance" in page_text(app)
    assert "Shree Ganesh" not in page_text(app) and "per ₹ lakh" not in page_text(app)


def test_clear_and_demo_ask_before_replacing_own_records(app):
    app.number_input(key="ob_grid_electricity").set_value(1000.0)
    click(app, "Save and continue")
    for action in ("Clear data", "Load demo"):
        click(app, action)
        assert len(app.session_state.ledger) == 1 and app.warning
        click(app, "Keep my data")
        assert len(app.session_state.ledger) == 1
    click(app, "Clear data")
    click(app, "Yes, continue")
    assert app.session_state.ledger.empty


def test_persist_can_be_switched_off(app, monkeypatch, tmp_path):
    monkeypatch.setenv("CARBONWISE_PERSIST", "0")
    click(app, "Load demo")
    assert not (tmp_path / "data").exists()


def test_setup_screen_in_hindi(app):
    app.radio(key="lang").set_value("हिन्दी").run()
    assert "अपना ताज़ा बिजली बिल भरें" in page_text(app)
    app.number_input(key="ob_grid_electricity").set_value(1000.0)
    click(app, "सेव करें और आगे बढ़ें")
    assert "अपने ईंधन का उपयोग भरें" in page_text(app)


def test_sample_profile_saved_by_an_older_version_is_dropped(tmp_path):
    shutil.copy(APP, tmp_path / "app.py")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "profile.json").write_text(json.dumps(dict(
        business="Shree Ganesh Auto Components", industry="Auto components", city="Pune",
        revenue_lakh=650.0, monthly_units=42000.0, unit_name="parts", discount_rate=12.0)))
    at = AppTest.from_file(str(tmp_path / "app.py"), default_timeout=60).run()
    assert at.session_state.profile["business"] == "" and at.session_state.profile["discount_rate"] == 12.0
