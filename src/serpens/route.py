import inspect
import typing
from collections.abc import Callable
from functools import wraps

from serpens.request import UserInput
from serpens.response import Response


class Router:
    registry: dict[str, Callable[..., Response]]

    def __init__(self) -> None:
        self.registry = {}

    def add(
        self, route: str
    ) -> Callable[[Callable[..., Response]], Callable[..., Response]]:
        def inner(func: Callable[..., Response]) -> Callable[..., Response]:

            @wraps(func)
            def wrapper(*args, **kwargs) -> Response:
                arguments: dict[str, typing.Any] = {}
                signature = inspect.signature(func)
                for param in signature.parameters.values():
                    if (
                        self._is_user_input_param(param.annotation)
                        and "user_input" in kwargs
                    ):
                        arguments[param.name] = UserInput(data=kwargs["user_input"])

                return func(**arguments)

            self.registry[route.strip("/")] = wrapper

            return wrapper

        return inner

    @staticmethod
    def _is_user_input_param(annotation: typing.Any):
        if annotation == UserInput:
            return True
        elif type(annotation) == typing.Union:
            return any(t == UserInput for t in typing.get_args(annotation))

        return False
