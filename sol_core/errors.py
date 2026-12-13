"""Exception hierarchy for sol-core."""


class ScopeError(Exception):
    """Base error for sol-core."""


class BudgetExhausted(ScopeError):
    """API credit or rate budget does not allow another call."""


class UniverseNotReady(ScopeError):
    """No market universe has been loaded yet."""


class ProviderError(ScopeError):
    """Upstream data provider returned an error."""

    def __init__(self, status: int | None, path: str, message: str = ""):
        self.status = status
        self.path = path
        super().__init__(f"provider error {status} on {path}: {message}".strip(": "))


class UnknownMetric(ScopeError):
    """Metric id is not registered."""


class InvalidParams(ScopeError):
    """Metric parameters are invalid."""


class LLMUnavailable(ScopeError):
    """The LLM provider is unreachable or failed."""


class InvalidQuery(ScopeError):
    """The query is well-formed JSON but refers to unknown metrics, parameters or patterns."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))
