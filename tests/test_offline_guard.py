import app.gemini as gemini_module
from app.config import settings


def test_tests_are_offline_and_use_a_temporary_cache():
    assert not settings.gemini_live, "Tests must not run with a live Gemini key"
    clients = [
        obj
        for obj in vars(gemini_module).values()
        if not isinstance(obj, type) and hasattr(obj, "cache_path")
    ]
    assert clients, "No Gemini client object found to check"
    for client in clients:
        assert "trace_test_cache_" in str(client.cache_path)