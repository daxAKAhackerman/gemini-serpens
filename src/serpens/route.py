from collections.abc import Callable

from serpens.response import Response


class Router:
    registry: dict[str, Callable[..., Response]]

    def __init__(self) -> None:
        self.registry = {}

    def add(self, route: str) -> Callable[[Callable[..., Response]], None]:
        def inner(func: Callable[..., Response]) -> None:
            self.registry[route.strip("/")] = func

        return inner
