"""FarsiEval — a rigorous, Persian-first evaluation toolkit for language models."""

from .dataset import CATEGORIES, SCORING_TYPES, DatasetError, Task, load_tasks
from .normalize import extract_numbers, normalize
from .providers import MockProvider, OllamaProvider, OpenAICompatibleProvider
from .runner import Pricing, RunReport, run_tasks
from .scoring import score
from .statistics import summarize, wilson_interval

__version__ = "0.1.0"

__all__ = [
    "CATEGORIES",
    "SCORING_TYPES",
    "DatasetError",
    "MockProvider",
    "OllamaProvider",
    "OpenAICompatibleProvider",
    "Pricing",
    "RunReport",
    "Task",
    "__version__",
    "extract_numbers",
    "load_tasks",
    "normalize",
    "run_tasks",
    "score",
    "summarize",
    "wilson_interval",
]
