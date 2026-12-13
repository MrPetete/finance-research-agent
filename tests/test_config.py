import importlib


def test_config_loads_model_names(monkeypatch):
    import src.config as config
    monkeypatch.setenv("MODEL_FAST", "provider/fast-model")
    monkeypatch.setenv("MODEL_SMART", "provider/smart-model")
    try:
        importlib.reload(config)
        assert config.settings.model_fast == "provider/fast-model"
        assert config.settings.model_smart == "provider/smart-model"
    finally:
        monkeypatch.undo()
        importlib.reload(config)
