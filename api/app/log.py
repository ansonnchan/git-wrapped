from contextvars import ContextVar

# counts for the current request, printed as one line when it ends
counts: ContextVar[dict[str, int] | None] = ContextVar("counts", default=None)


def count(name: str, amount: int = 1) -> None:
    current = counts.get()
    if current is not None:
        current[name] = current.get(name, 0) + amount
