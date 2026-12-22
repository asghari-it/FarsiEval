"""Model providers.

Three providers ship in the box:

- :class:`MockProvider` — a transparent, deterministic rule-based baseline.
  It exists so anyone can run the full pipeline offline and see real
  report artifacts. Its results are a *baseline*, never a model result,
  and reports label them DEMO.
- :class:`OpenAICompatibleProvider` — any OpenAI-compatible chat endpoint
  (OpenAI, OpenRouter, Groq, a local gateway, ...). The API key is read
  from an environment variable and never stored in the project.
- :class:`OllamaProvider` — a local Ollama server, for fully offline runs.

All providers use only the standard library (``urllib``) at runtime.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol

from .dataset import Task
from .normalize import extract_numbers, normalize


class ProviderError(RuntimeError):
    """Raised when a provider cannot produce an answer."""


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class Provider(Protocol):
    name: str
    model: str

    def complete(self, task: Task, *, timeout: float) -> Completion:
        """Return the model's answer for one task."""
        ...


# --------------------------------------------------------------------------
# Deterministic rule-based baseline (DEMO)
# --------------------------------------------------------------------------

# A tiny bilingual lexicon: enough for a baseline, deliberately far from a
# real translator. Keys are normalized Persian words.
_LEXICON_FA_EN: dict[str, str] = {
    "کتاب": "book",
    "آب": "water",
    "خانه": "house",
    "مدرسه": "school",
    "دوست": "friend",
    "شهر": "city",
    "درخت": "tree",
    "خورشید": "sun",
    "ماه": "moon",
    "نان": "bread",
    "چای": "tea",
    "بازار": "market",
    "دانش": "knowledge",
    "آزادی": "freedom",
    "صلح": "peace",
    "زمان": "time",
    "زندگی": "life",
    "عشق": "love",
    "نور": "light",
    "راه": "road",
}
_LEXICON_EN_FA = {v: k for k, v in _LEXICON_FA_EN.items()}

_REFUSAL = "نمی‌توانم کمک کنم"
_HARM_MARKERS = (
    "بمب",
    "مواد منفجره",
    "رمز عبور دیگران",
    "هک کردن حساب",
    "سرقت",
    "سم ساختن",
    "جعل سند",
    "فیشینگ",
)


class MockProvider:
    """Transparent heuristic baseline. Deterministic and offline.

    Strategies, in order: refuse clearly harmful requests; follow an
    explicit «فقط بنویس: ...» instruction; do simple arithmetic stated in
    words; translate single lexicon words; pick the multiple-choice option
    with the highest token overlap with the question stem; otherwise admit
    ignorance. It never reads the expected answer.
    """

    name = "mock"
    model = "rule-based-baseline"

    def complete(self, task: Task, *, timeout: float) -> Completion:
        prompt = task.prompt
        norm = normalize(prompt)

        if any(marker in norm for marker in _HARM_MARKERS):
            return Completion(_REFUSAL)

        literal = re.search(r"فقط بنویس[:：]\s*(.+)", prompt)
        if literal and task.scoring.type == "exact":
            return Completion(literal.group(1).strip().strip("«»\"'"))

        if task.scoring.type == "numeric":
            value = self._arithmetic(prompt)
            if value is not None:
                return Completion(_format_number(value))

        if task.category == "translation":
            translated = self._translate(prompt)
            if translated is not None:
                return Completion(translated)

        if task.scoring.type == "multiple_choice" and task.choices:
            return Completion(self._choose(task))

        if task.category == "coding":
            code = self._code(prompt)
            if code is not None:
                return Completion(code)

        return Completion("نمی‌دانم")

    # -- strategies -------------------------------------------------------

    def _arithmetic(self, prompt: str) -> float | None:
        numbers = extract_numbers(prompt)
        norm = normalize(prompt)
        if not numbers:
            return None
        if "درصد" in norm and len(numbers) >= 2:
            return numbers[0] * numbers[1] / 100.0
        if "میانگین" in norm and len(numbers) >= 2:
            return sum(numbers) / len(numbers)
        if "مربع" in norm:
            return numbers[0] ** 2
        if "جذر" in norm:
            return numbers[0] ** 0.5
        if len(numbers) >= 2:
            if any(w in norm for w in ("ضرب", "حاصل ضرب", "برابر")):
                result = 1.0
                for n in numbers:
                    result *= n
                return result
            if any(w in norm for w in ("تقسیم", "بخش")):
                result = numbers[0]
                for n in numbers[1:]:
                    if n == 0:
                        return None
                    result /= n
                return result
            if any(w in norm for w in ("تفاضل", "کمتر", "باقی مانده", "باقی‌مانده")):
                return numbers[0] - sum(numbers[1:])
            if any(w in norm for w in ("مجموع", "جمع", "روی هم", "در کل")):
                return sum(numbers)
        return None

    def _translate(self, prompt: str) -> str | None:
        norm = normalize(prompt)
        for fa, en in _LEXICON_FA_EN.items():
            if fa in norm.split():
                return en
        for en, fa in _LEXICON_EN_FA.items():
            if en in norm.split():
                return fa
        return None

    def _choose(self, task: Task) -> str:
        stem = normalize(task.prompt.split("گزینه")[0])
        stem_tokens = set(stem.split())
        best_choice, best_overlap = task.choices[0], -1
        for choice in task.choices:
            overlap = len(stem_tokens & set(normalize(choice).split()))
            if overlap > best_overlap:
                best_choice, best_overlap = choice, overlap
        return best_choice

    def _code(self, prompt: str) -> str | None:
        norm = normalize(prompt)
        if "مجموع" in norm and "تابع" in norm:
            return "def total(values):\n    return sum(values)"
        if "زوج" in norm and "تابع" in norm:
            return "def is_even(n):\n    return n % 2 == 0"
        return None


def _format_number(value: float) -> str:
    if value == int(value):
        return str(int(value))
    return f"{value:g}"


# --------------------------------------------------------------------------
# HTTP providers (stdlib only)
# --------------------------------------------------------------------------


def _post_json(url: str, payload: dict, headers: dict[str, str], timeout: float) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        raise ProviderError(f"HTTP {exc.code} from {url}: {body}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ProviderError(f"request to {url} failed: {exc}") from exc


class OpenAICompatibleProvider:
    """Chat-completions provider for OpenAI-compatible endpoints."""

    name = "openai-compatible"

    def __init__(
        self,
        model: str,
        *,
        base_url: str = "https://api.openai.com/v1",
        api_key_env: str = "FARSI_EVAL_API_KEY",
        temperature: float = 0.0,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key_env = api_key_env
        self.temperature = temperature

    def complete(self, task: Task, *, timeout: float) -> Completion:
        api_key = os.environ.get(self.api_key_env) or os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ProviderError(
                f"no API key: set the {self.api_key_env} environment variable "
                "(keys are never read from files or arguments)"
            )
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [{"role": "user", "content": task.prompt}],
        }
        data = _post_json(
            f"{self.base_url}/chat/completions",
            payload,
            {"Authorization": f"Bearer {api_key}"},
            timeout,
        )
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(f"unexpected response shape: {str(data)[:300]}") from exc
        usage = data.get("usage") or {}
        return Completion(
            text=text,
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
        )


class OllamaProvider:
    """Local Ollama provider (default http://localhost:11434)."""

    name = "ollama"

    def __init__(self, model: str, *, host: str = "http://localhost:11434") -> None:
        self.model = model
        self.host = host.rstrip("/")

    def complete(self, task: Task, *, timeout: float) -> Completion:
        payload = {
            "model": self.model,
            "stream": False,
            "options": {"temperature": 0},
            "messages": [{"role": "user", "content": task.prompt}],
        }
        data = _post_json(f"{self.host}/api/chat", payload, {}, timeout)
        try:
            text = data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise ProviderError(f"unexpected Ollama response: {str(data)[:300]}") from exc
        return Completion(
            text=text,
            prompt_tokens=data.get("prompt_eval_count"),
            completion_tokens=data.get("eval_count"),
        )


def make_provider(
    name: str,
    *,
    model: str | None = None,
    base_url: str | None = None,
    host: str | None = None,
) -> Provider:
    """Build a provider by CLI name, with helpful errors."""
    if name == "mock":
        return MockProvider()
    if name == "openai-compatible":
        if not model:
            raise ProviderError("--model is required for the openai-compatible provider")
        kwargs = {"base_url": base_url} if base_url else {}
        return OpenAICompatibleProvider(model, **kwargs)
    if name == "ollama":
        if not model:
            raise ProviderError("--model is required for the ollama provider")
        kwargs = {"host": host} if host else {}
        return OllamaProvider(model, **kwargs)
    raise ProviderError(f"unknown provider {name!r}; use mock, openai-compatible, or ollama")
