"""Strict request/response DTOs for M5 Tool Layer POST /fetch."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl


class FetchRequestDTO(BaseModel):
    url: HttpUrl
    method: Literal["GET", "POST"] = "GET"
    headers: dict[str, str] = Field(default_factory=dict)
    json_body: dict[str, Any] | None = None
    bypass_cache: bool = False
    check_robots: bool = True


class LLMRelayRequestDTO(BaseModel):
    url: HttpUrl
    headers: dict[str, str] = Field(default_factory=dict)
    json_body: dict[str, Any]
