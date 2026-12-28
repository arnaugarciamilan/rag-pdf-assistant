"""GeminiClient: se adapta a modelos que rechazan `temperature` o el nivel de razonamiento."""

import json
from typing import Any

import pytest
from google.genai import errors, types

from config import Settings
from errors import LLMServiceError, ModelUnavailableError
from llm_client import GeminiClient
from schemas import SearchPlan

OK = {"needs_documents": True, "search_query": "plazo"}


def response(payload: dict[str, Any]) -> types.GenerateContentResponse:
    part = types.Part(text=json.dumps(payload))
    content = types.Content(role="model", parts=[part])
    return types.GenerateContentResponse(candidates=[types.Candidate(content=content)])


def bad_request(message: str) -> errors.ClientError:
    return errors.ClientError(400, {"error": {"message": message, "status": "INVALID_ARGUMENT"}})


class FakeModels:
    def __init__(self, reject: set[str]) -> None:
        self.reject = reject
        self.configs: list[types.GenerateContentConfig] = []

    def generate_content(
        self, model: str, contents: str, config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse:
        self.configs.append(config)
        if "temperature" in self.reject and config.temperature is not None:
            raise bad_request("temperature is not supported for this model")
        if "thinking" in self.reject and config.thinking_config is not None:
            raise bad_request("thinking level is not supported")
        return response(OK)


def make_client(
    reject: set[str], thinking_level: str = "medium"
) -> tuple[GeminiClient, FakeModels]:
    settings = Settings(_env_file=None, gemini_api_key="x", thinking_level=thinking_level)  # type: ignore[call-arg]
    client = GeminiClient(settings)
    models = FakeModels(reject)
    client._client = type("C", (), {"models": models})()  # type: ignore[assignment]
    return client, models


def test_drops_temperature_and_remembers() -> None:
    client, models = make_client({"temperature"})
    assert client.generate("x", "sys", SearchPlan, "test").search_query == "plazo"
    assert models.configs[0].temperature is not None
    assert models.configs[-1].temperature is None
    client.generate("x", "sys", SearchPlan, "test")
    assert models.configs[-1].temperature is None
    assert len(models.configs) == 3  # 2 intentos la primera vez, 1 la segunda


def test_drops_both_temperature_and_thinking() -> None:
    client, models = make_client({"temperature", "thinking"})
    assert client.generate("x", "sys", SearchPlan, "test").needs_documents is True
    last = models.configs[-1]
    assert last.temperature is None and last.thinking_config is None


def test_other_errors_are_raised() -> None:
    client, models = make_client(set())

    def boom(**_: Any) -> types.GenerateContentResponse:
        raise bad_request("API key not valid")

    models.generate_content = boom  # type: ignore[method-assign,assignment]
    with pytest.raises(LLMServiceError, match="API key not valid"):
        client.generate("x", "sys", SearchPlan, "test")


class QuotaModels:
    """Simula modelos sin cuota y apunta a cuál se llama cada vez."""

    def __init__(self, exhausted: set[str], code: int = 429) -> None:
        self.exhausted = exhausted
        self.code = code
        self.calls: list[str] = []

    def generate_content(
        self, model: str, contents: str, config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse:
        self.calls.append(model)
        if model in self.exhausted:
            raise errors.APIError(self.code, {"error": {"message": "quota", "status": "X"}})
        return response(OK)


def quota_client(models: QuotaModels, fallback: str = "reserva") -> GeminiClient:
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None,
        gemini_api_key="x",
        chat_model="principal",
        chat_fallback_model=fallback,
    )
    client = GeminiClient(settings)
    client._client = type("C", (), {"models": models})()  # type: ignore[assignment]
    return client


@pytest.fixture
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("llm_client.time.sleep", lambda _: None)


@pytest.mark.parametrize("code", [429, 503])
def test_falls_back_and_skips_primary_for_a_while(code: int) -> None:
    models = QuotaModels({"principal"}, code)
    client = quota_client(models)
    assert client.generate("x", "sys", SearchPlan, "test").search_query == "plazo"
    client.generate("x", "sys", SearchPlan, "test")
    assert models.calls == ["principal", "reserva", "reserva"]
    client._primary_paused_until = 0.0  # pasada la pausa, se vuelve a probar el principal
    client.generate("x", "sys", SearchPlan, "test")
    assert models.calls[-2:] == ["principal", "reserva"]


def test_primary_is_used_when_available() -> None:
    models = QuotaModels(set())
    quota_client(models).generate("x", "sys", SearchPlan, "test")
    assert models.calls == ["principal"]


@pytest.mark.usefixtures("no_sleep")
def test_clear_message_when_both_models_are_exhausted() -> None:
    client = quota_client(QuotaModels({"principal", "reserva"}))
    with pytest.raises(ModelUnavailableError, match="límite de uso"):
        client.generate("x", "sys", SearchPlan, "test")


@pytest.mark.usefixtures("no_sleep")
def test_without_fallback_it_retries_the_primary() -> None:
    models = QuotaModels({"principal"})
    with pytest.raises(ModelUnavailableError):
        quota_client(models, fallback="").generate("x", "sys", SearchPlan, "test")
    assert models.calls == ["principal"] * 4
