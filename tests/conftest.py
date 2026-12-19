from dotenv import load_dotenv

load_dotenv()  # live tests read SEC_UA from .env
import pytest


@pytest.fixture
def conflicting_research():
    return {
        "company": "Example Company",
        "sources": [
            {"source_id": "S01", "publisher": "Example source A", "url": "https://example.com/a", "content_class": "synthetic"},
            {"source_id": "S02", "publisher": "Example source B", "url": "https://example.com/b", "content_class": "synthetic"},
        ],
        "raw_data": [
            {"source_id": "S01", "metric": "Revenue", "unit": "CNY", "value": 100, "fiscal_year_end": "2024-12-31"},
            {"source_id": "S02", "metric": "Revenue", "unit": "CNY", "value": 125, "fiscal_year_end": "2024-12-31"},
        ],
    }
