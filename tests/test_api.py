import pytest
from fastapi import Depends, HTTPException
from backend.app.core.security import require_api_key
from backend.app.core.config import settings


def test_api_key_verification_success():
    """Verify require_api_key accepts configured API key."""
    result = require_api_key(x_api_key=settings.API_KEY)
    assert result == settings.API_KEY


def test_api_key_verification_failure():
    """Verify require_api_key rejects missing or mismatched API key."""
    with pytest.raises(HTTPException) as exc_info:
        require_api_key(x_api_key="wrong-key")
    assert exc_info.value.status_code == 401

    with pytest.raises(HTTPException) as exc_info_none:
        require_api_key(x_api_key=None)
    assert exc_info_none.value.status_code == 401
