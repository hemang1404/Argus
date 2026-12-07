"""``ArgusConfig.validate`` with ``provider='auto'`` and ProviderStorage-held keys (#56)."""

import pytest

from argus.config import ArgusConfig
from argus.providers.models import ProviderConfig
from argus.providers.storage import ProviderStorage
from argus.runtime.controller import RecoveryController

_ENV = (
    "ARGUS_PROVIDER",
    "OPENAI_API_KEY",
    "DEEPSEEK_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "GROQ_API_KEY",
    "OPENROUTER_API_KEY",
)


@pytest.fixture(autouse=True)
def no_ambient_provider(monkeypatch: pytest.MonkeyPatch):
    """No credential env vars and no host CLI unless a test adds them."""
    for name in _ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("argus.providers.antigravity.find_antigravity_cli", lambda *a, **k: None)


def _host_cli(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setattr("argus.providers.antigravity.find_antigravity_cli", lambda *a, **k: tmp_path / "agy")


@pytest.mark.parametrize("model", [None, "gpt-4o"])
def test_auto_resolves_to_stored_active_provider(model):
    ProviderStorage().save_provider(ProviderConfig.from_preset("openai", api_key="sk-test", model="gpt-4o-mini"))

    config = ArgusConfig(provider="auto", model=model)

    assert config.validate() == []
    assert config.ladder_models() == [model or "gpt-4o-mini"]
    with RecoveryController(config=config) as controller:
        controller._get_adapter()
        assert controller.selected_provider == "openai"


def test_auto_prefers_stored_provider_over_host_cli(monkeypatch, tmp_path):
    _host_cli(monkeypatch, tmp_path)
    ProviderStorage().save_provider(ProviderConfig.from_preset("groq", api_key="gsk-test"))

    assert ArgusConfig(provider="auto").ladder_models() == ["openai/gpt-oss-120b"]


@pytest.mark.parametrize("model", [None, "gemini-3.8-pro"])
def test_auto_resolves_to_host_cli_without_stored_provider(monkeypatch, tmp_path, model):
    _host_cli(monkeypatch, tmp_path)

    config = ArgusConfig(provider="auto", model=model)

    assert config.validate() == []
    expected = [model] if model else ["gemini-3.8-flash-low", "gemini-3.8-flash-high"]
    assert config.ladder_models() == expected


def test_auto_host_cli_without_escalation_uses_controller_host_model(monkeypatch, tmp_path):
    _host_cli(monkeypatch, tmp_path)

    config = ArgusConfig(provider="auto", escalation_enabled=False)

    assert config.ladder_models() == ["gemini-3.8-flash-low"]


def test_auto_stored_local_provider_needs_no_price_or_key():
    ProviderStorage().save_provider(ProviderConfig.from_preset("ollama", model="my-local-model"))

    assert ArgusConfig(provider="auto").validate() == []


def test_auto_stored_provider_without_key_is_reported():
    ProviderStorage().save_provider(ProviderConfig.from_preset("openai"))

    issues = ArgusConfig(provider="auto").validate()

    assert any("API key is not configured for provider 'openai'" in issue for issue in issues)


@pytest.mark.parametrize("model", [None, "gpt-4o"])
def test_auto_with_nothing_to_discover_is_reported(model):
    issues = ArgusConfig(provider="auto", model=model).validate()

    assert any("no stored active provider" in issue for issue in issues)


_KEYED = [
    ("deepseek", "deepseek"),
    ("DeepSeek", "deepseek"),
    ("openai", "openai"),
    ("gemini", "gemini"),
    ("gemini", "google"),
    ("groq", "groq"),
    ("openrouter", "openrouter"),
]


@pytest.mark.parametrize("provider,stored_as", _KEYED)
def test_stored_key_satisfies_validate(provider, stored_as):
    ProviderStorage().set_api_key(stored_as, "test-key")

    assert ArgusConfig(provider=provider).validate() == []


@pytest.mark.parametrize("provider", ["deepseek", "DeepSeek", "OpenAI", "gemini", "groq", "openrouter"])
def test_missing_key_is_reported(provider):
    issues = ArgusConfig(provider=provider).validate()

    assert any("API_KEY" in issue for issue in issues)


@pytest.mark.parametrize("stored_as", ["google", "gemini"])
def test_auto_gemini_accepts_the_google_alias_key(monkeypatch, stored_as):
    ProviderStorage().save_provider(ProviderConfig.from_preset("gemini", model="gemini-2.5-flash"))
    monkeypatch.setenv("GOOGLE_API_KEY" if stored_as == "google" else "GEMINI_API_KEY", "g-key")

    assert ArgusConfig(provider="auto").validate() == []
    assert ProviderStorage().get_active_provider().api_key == "g-key"


def test_auto_deepseek_honours_config_deepseek_api_key():
    ProviderStorage().save_provider(ProviderConfig.from_preset("deepseek"))

    assert ArgusConfig(provider="auto", deepseek_api_key="ds-key").validate() == []


def test_auto_discovery_logs_warning_on_storage_error(monkeypatch, caplog):
    def _boom(self):
        raise RuntimeError("corrupt storage")

    monkeypatch.setattr(ProviderStorage, "get_active_provider", _boom)

    with caplog.at_level("WARNING", logger="argus.config"):
        issues = ArgusConfig(provider="auto").validate()

    assert any("no stored active provider" in issue for issue in issues)
    assert any("corrupt storage" in rec.message for rec in caplog.records)
