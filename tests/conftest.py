"""Keep the test suite offline and away from the real Gemini cache.

Tests must never call the live Gemini API (slow, flaky, and they would consume the
rate-limit quota needed for real evaluation runs), and they must never read or rewrite
the real cache/gemini_cache.json, which holds saved demo runs.
"""
import os
import tempfile
from pathlib import Path

import pytest

os.environ["GEMINI_API_KEY"] = ""

import app.config as _config  # noqa: E402

_TMP_CACHE = Path(tempfile.mkdtemp(prefix="trace_test_cache_"))
_config.CACHE_DIR = _TMP_CACHE
_config.settings.gemini_api_key = ""


@pytest.fixture(autouse=True)
def _offline_and_isolated_cache():
    """Run before every test: no API key, and every Gemini client uses the temp cache."""
    os.environ["GEMINI_API_KEY"] = ""
    _config.settings.gemini_api_key = ""
    import app.gemini as gemini_module

    for obj in list(vars(gemini_module).values()):
        if not isinstance(obj, type) and hasattr(obj, "cache_path"):
            obj.cache_path = _TMP_CACHE / "gemini_cache.json"
    yield
