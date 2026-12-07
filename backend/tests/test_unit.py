import jwt
import pytest
from pydantic import ValidationError
from decimal import Decimal
from app.services.telemetry_service import calculate_dew_point

from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_iot_api_key,
    hash_api_key,
    hash_password,
    verify_password,
)
from app.schemas.dto import PassportUpsert, TelemetryBatchIn


def test_password_hashing_and_verification():
    raw_password = "StrongPassword123!"
    hashed = hash_password(raw_password)

    assert hashed != raw_password
    assert verify_password(raw_password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_token_creation_and_decoding():
    token = create_access_token(
        subject="researcher@nure.ua",
        role="researcher",
    )
    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )

    assert payload["sub"] == "researcher@nure.ua"
    assert payload["role"] == "researcher"
    assert "exp" in payload


def test_iot_api_key_generation_and_hashing():
    raw_key, prefix, key_hash = generate_iot_api_key()

    assert raw_key.startswith(prefix)
    assert len(key_hash) == 64  # SHA-256 hex digest
    assert hash_api_key(raw_key) == key_hash


def test_passport_validation_rejects_invalid_humidity_bounds():
    with pytest.raises(ValidationError):
        PassportUpsert(
            min_temp=-20.0,
            max_temp=50.0,
            min_humidity=10.0,
            max_humidity=150.0,  # Помилка: вологість не може перевищувати 100%
            min_pressure_hpa=950.0,
            max_pressure_hpa=1050.0,
            ip_protection_class="IP65",
        )


def test_telemetry_batch_rejects_empty_packets():
    with pytest.raises(ValidationError):
        TelemetryBatchIn(packets=[])


def test_calculate_dew_point():
    dp_humid = calculate_dew_point(Decimal("20.00"), Decimal("95.00"))
    assert Decimal("19.00") <= dp_humid <= Decimal("19.30")

    dp_dry = calculate_dew_point(Decimal("25.00"), Decimal("40.00"))
    assert Decimal("10.00") <= dp_dry <= Decimal("11.00")