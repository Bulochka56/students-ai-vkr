"""Интерфейс провайдера LLM и заглушки.

Провайдер выбирается настройкой NOTES_LLM_PROVIDER (stub / llama_cpp / gigachat). Сравнение зарубежных,
отечественных и локальных моделей идёт в research_nlp; сюда добавляется победитель или все:
достаточно реализовать LLMProvider и зарегистрировать класс в _PROVIDERS.
"""

from dataclasses import asdict, dataclass
from typing import Literal, Protocol

import httpx

from app.config import Settings


@dataclass
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str | None = None


class LLMError(RuntimeError):
    """Ошибка обращения к провайдеру (сеть, ключ, лимиты)."""


class LLMTimeout(LLMError):
    """Провайдер не ответил за отведённое время."""


class LLMProvider(Protocol):
    name: str

    def complete(
        self, messages: list[ChatMessage], *, temperature: float = 0.0, max_tokens: int | None = None
    ) -> LLMResult: ...


class StubLLMProvider:
    """Не обращается к сети: возвращает фиксированный текст."""

    name = "stub"

    def __init__(self, settings: Settings | None = None):
        pass

    def complete(self, messages, *, temperature=0.0, max_tokens=None) -> LLMResult:
        return LLMResult(text="[заглушка LLM] Ответ модели появится после подключения провайдера.",
                         provider=self.name, model=None)


class LlamaCppProvider:
    """Вызывает локальный llama-server через Chat Completions API."""

    name = "llama_cpp"

    def __init__(self, settings: Settings):
        self._url = f"http://127.0.0.1:{settings.llama_cpp_port}/v1/chat/completions"
        self._model = settings.llama_cpp_model
        self._timeout = settings.llama_cpp_timeout_seconds

    def complete(
        self, messages: list[ChatMessage], *, temperature: float = 0.0, max_tokens: int | None = None
    ) -> LLMResult:
        payload = {
            "model": self._model,
            "messages": [asdict(message) for message in messages],
            "temperature": temperature,
            "stream": False,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        try:
            with httpx.Client(timeout=self._timeout, trust_env=False) as client:
                response = client.post(self._url, json=payload)
                response.raise_for_status()
                choice = response.json()["choices"][0]
                content = choice["message"]["content"]
            if choice["finish_reason"] != "stop" or not isinstance(content, str) or not content.strip():
                raise LLMError("Некорректный ответ llama.cpp")
        except httpx.TimeoutException as exc:
            raise LLMTimeout("Истекло время ожидания llama.cpp") from exc
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError) as exc:
            raise LLMError("Не удалось получить ответ llama.cpp") from exc
        return LLMResult(text=content.strip(), provider=self.name, model=self._model)


class GigaChatProvider:
    """Заготовка под GigaChat. Ключ берётся из переменных окружения GIGACHAT_CREDENTIALS и
    GIGACHAT_SCOPE (через Settings), в код и в git не попадает. Вызов API пока не реализован."""

    name = "gigachat"

    def __init__(self, settings: Settings):
        if settings.gigachat_credentials is None:
            raise LLMError("Не задана переменная окружения GIGACHAT_CREDENTIALS")
        self._credentials = settings.gigachat_credentials.get_secret_value()
        self._scope = settings.gigachat_scope
        self._model = settings.gigachat_model

    def complete(self, messages, *, temperature=0.0, max_tokens=None) -> LLMResult:
        # TODO: получить токен (OAuth, scope) и вызвать chat/completions; учесть сертификат НУЦ Минцифры.
        raise LLMError("GigaChat пока не подключён")


_PROVIDERS: dict[str, type] = {
    "stub": StubLLMProvider,
    "llama_cpp": LlamaCppProvider,
    "gigachat": GigaChatProvider,
}


def get_llm_provider(settings: Settings) -> LLMProvider:
    try:
        cls = _PROVIDERS[settings.llm_provider]
    except KeyError:
        raise ValueError(
            f"Неизвестный провайдер LLM: {settings.llm_provider!r}. Доступны: {sorted(_PROVIDERS)}"
        ) from None
    return cls(settings)
