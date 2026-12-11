"""Интерфейс провайдера LLM и заглушки.

Провайдер выбирается настройкой NOTES_LLM_PROVIDER (stub / gigachat). Сравнение зарубежных,
отечественных и локальных моделей идёт в research_nlp; сюда добавляется победитель или все:
достаточно реализовать LLMProvider и зарегистрировать класс в _PROVIDERS.
"""

from dataclasses import dataclass
from typing import Literal, Protocol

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
        raise NotImplementedError("GigaChat пока не подключён")


_PROVIDERS: dict[str, type] = {"stub": StubLLMProvider, "gigachat": GigaChatProvider}


def get_llm_provider(settings: Settings) -> LLMProvider:
    try:
        cls = _PROVIDERS[settings.llm_provider]
    except KeyError:
        raise ValueError(
            f"Неизвестный провайдер LLM: {settings.llm_provider!r}. Доступны: {sorted(_PROVIDERS)}"
        ) from None
    return cls(settings)
