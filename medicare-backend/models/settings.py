"""User settings and preferences schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class SettingsUpdateRequest(BaseModel):
    theme: str | None = None
    language: str | None = None
    voice_enabled: bool | None = None
    sound_enabled: bool | None = None
    notification_enabled: bool | None = None
    volume: int | None = Field(default=None, ge=0, le=100)
    speech_rate: float | None = Field(default=None, ge=0.5, le=2.0)
    snooze_minutes: int | None = Field(default=None, ge=1, le=60)
    notification_grace_minutes: int | None = Field(default=None, ge=1, le=180)
    timezone: str | None = None

    @field_validator("theme")
    @classmethod
    def check_theme(cls, v: str | None) -> str | None:
        if v is not None and v not in {"Light", "Dark"}:
            raise ValueError("theme must be 'Light' or 'Dark'")
        return v

    @field_validator("language")
    @classmethod
    def check_language(cls, v: str | None) -> str | None:
        if v is not None and v not in {"en", "ta"}:
            raise ValueError("language must be 'en' or 'ta'")
        return v


class SettingsResponse(BaseModel):
    id: str
    user_id: str
    theme: str = "Light"
    language: str = "en"
    voice_enabled: bool = True
    sound_enabled: bool = True
    notification_enabled: bool = True
    volume: int = 80
    speech_rate: float = 0.9
    snooze_minutes: int = 5
    notification_grace_minutes: int = 15
    timezone: str = "Asia/Kolkata"
