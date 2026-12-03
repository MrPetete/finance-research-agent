def test_config_loads_model_names():
    from src.config import settings
    assert isinstance(settings.model_fast, str)
    assert len(settings.model_fast) > 0
