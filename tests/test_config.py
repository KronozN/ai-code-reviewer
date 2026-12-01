"""
Unit tests for application settings
"""

from app.core.config import settings


def test_settings_defaults():
    assert settings.APP_NAME == "AI Code Reviewer"
    assert settings.PORT == 8000
    assert settings.FRONTEND_URL == "http://localhost:3000"


def test_allowed_file_types_parsed_as_list():
    assert isinstance(settings.ALLOWED_FILE_TYPES, list)
    assert ".py" in settings.ALLOWED_FILE_TYPES
    assert ".js" in settings.ALLOWED_FILE_TYPES


def test_allowed_origins_is_list():
    assert isinstance(settings.ALLOWED_ORIGINS, list)
