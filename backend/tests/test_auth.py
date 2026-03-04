import uuid

import pytest

from app.services.auth import create_access_token, decode_token


def test_create_and_decode_token():
    """Create a token, decode it, and verify the sub claim matches."""
    user_id = str(uuid.uuid4())
    token = create_access_token(user_id)
    payload = decode_token(token)
    assert payload["sub"] == user_id
    assert "exp" in payload


def test_expired_token():
    """Create a token with negative expiry and verify decode raises ValueError."""
    user_id = str(uuid.uuid4())
    token = create_access_token(user_id, expiry_minutes=-1)
    with pytest.raises(ValueError, match="Invalid token"):
        decode_token(token)
