"""Optional server-side writing provider boundary for M6.

No network client, API key or project-data transmission exists in this module.
The default provider is deterministic offline templates. A mock provider is
available only for local mock-only tests and never claims to be a real AI call.
Any unavailable/unapproved provider falls back deterministically.
"""
from __future__ import annotations

from django.conf import settings


class WritingProvider:
    name = "offline"
    mode = "deterministic"

    def generate(self, project, base_suggestions: dict) -> dict:
        return base_suggestions


class OfflineWritingProvider(WritingProvider):
    name = "offline"
    mode = "deterministic"

    def generate(self, project, base_suggestions: dict) -> dict:
        return base_suggestions


class MockWritingProvider(WritingProvider):
    """Mock-only test provider. It makes no external calls and returns validated template copy."""

    name = "mock"
    mode = "mock"

    def generate(self, project, base_suggestions: dict) -> dict:
        return base_suggestions


PROVIDERS = {
    "offline": OfflineWritingProvider,
    "mock": MockWritingProvider,
}


def get_provider(name: str):
    return PROVIDERS.get(str(name or "offline").lower())


def generate_project_copy(project, *, provider: str = "offline", opt_in: bool = False) -> dict:
    """Return generated suggestions plus provider metadata; deterministic fallback on any issue."""
    from analytics.services import m6_copy

    base = m6_copy.generate_deterministic(project)
    requested = str(provider or "offline").lower()
    info = {
        "provider": "offline",
        "mode": "deterministic",
        "requested": requested,
        "opt_in": bool(opt_in),
        "fallback": False,
        "external_calls": 0,
    }
    if requested == "offline":
        suggestions = OfflineWritingProvider().generate(project, base)
        return {"suggestions": suggestions, "provider": info}
    if not opt_in:
        info["mode"] = "deterministic_fallback"
        info["fallback"] = True
        info["reason"] = "Provider is opt-in only; used deterministic offline templates."
        return {"suggestions": OfflineWritingProvider().generate(project, base), "provider": info}
    if requested == "mock":
        if not bool(getattr(settings, "M6_ALLOW_MOCK_PROVIDER", False)):
            info["mode"] = "deterministic_fallback"
            info["fallback"] = True
            info["reason"] = "Mock provider is disabled in local settings; used deterministic offline templates."
            return {"suggestions": OfflineWritingProvider().generate(project, base), "provider": info}
        provider_instance = MockWritingProvider()
        suggestions = provider_instance.generate(project, base)
        info.update({"provider": "mock", "mode": "mock", "fallback": False})
        return {"suggestions": suggestions, "provider": info}
    # Unknown or unsupported providers always fall back offline; no real provider is wired.
    info["mode"] = "deterministic_fallback"
    info["fallback"] = True
    info["reason"] = f"Provider '{requested}' is not available in this local build; used deterministic offline templates."
    return {"suggestions": OfflineWritingProvider().generate(project, base), "provider": info}
