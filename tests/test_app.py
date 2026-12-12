"""Smoke test for the Streamlit app: it renders every tab without exceptions and reacts to filters."""
import os
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest


def _run():
    os.chdir(ROOT)
    return AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=120).run()


def test_app_renders_without_errors():
    at = _run()
    assert not at.exception
    assert len(at.tabs) == 7 and len(at.metric) >= 6


def test_cohort_filter_changes_numbers():
    at = _run()
    all_n = at.metric[0].value
    at.multiselect[0].set_value(["C3"]).run()
    assert not at.exception
    assert at.metric[0].value != all_n and at.metric[0].value == "50"
