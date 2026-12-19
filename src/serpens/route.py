import inspect
import mimetypes
import pathlib
import typing
from collections.abc import Callable
from functools import wraps

from cryptography.x509 import Certificate

from serpens.request import ClientTLSCertificate, SensitiveUserInput, UserInput
from serpens.response import (
    DEFAULT_MIMETYPE,
    ClientCertificateResponse,
    InputResponse,
    InputStatusCode,
    Mimetype,
    PermanentFailureResponse,
    PermanentFailureStatusCode,
    Response,
    RobotsTxtEntry,
    SuccessResponse,
)


class Router:
    registry: dict[str, Callable[..., Response]]

    def __init__(self) -> None:
        self.registry = {}

    def add_static_file(
        self, route: str, file_path: str, mimetype: Mimetype | None = None
    ) -> None:
        def return_static_file(*args: tuple, **kwargs: dict) -> SuccessResponse:
            with open(file_path, "r") as f:
                return SuccessResponse(
                    body=f.read(),
                    mimetype=mimetype
                    or _get_mimetype_for_path(file_path)
                    or DEFAULT_MIMETYPE,
                )

        self.registry[route.strip("/*")] = return_static_file

    def add_static_directory(
        self, route: str, dir_path: str, mimetype: Mimetype | None = None
    ) -> None:
        base_dir = pathlib.Path(dir_path).resolve()

        def return_static_file(
            *args: tuple, **kwargs: dict
        ) -> PermanentFailureResponse | SuccessResponse:
            if (
                "path" not in kwargs
                or "\x00" in kwargs["path"]
                or not isinstance(kwargs["path"], str)
            ):
                return PermanentFailureResponse()

            file_path = (base_dir / kwargs["path"]).resolve()

            if not file_path.is_relative_to(base_dir):
                return PermanentFailureResponse()

            if file_path.is_dir():
                if (file_path / "index.gmi").is_file():
                    file_path = file_path / "index.gmi"
                elif (file_path / "index.gemini").is_file():
                    file_path = file_path / "index.gemini"

            if not file_path.is_file():
                return PermanentFailureResponse(
                    code=PermanentFailureStatusCode.NOT_FOUND
                )

            with open(file_path, "r") as f:
                return SuccessResponse(
                    body=f.read(),
                    mimetype=mimetype
                    or _get_mimetype_for_path(str(file_path))
                    or DEFAULT_MIMETYPE,
                )

        self.registry[route.strip("/*") + "/*"] = return_static_file

    def add_robots_txt(self, statements: list[RobotsTxtEntry]) -> None:
        def return_robots_txt(*args: tuple, **kwargs: dict) -> SuccessResponse:
            content = ""
            for statement in statements:
                content += f"User-Agent: {statement.user_agent}\r\n"
                for path in statement.paths:
                    content += f"Disallow: {path}\r\n"
                content += "\r\n"
            return SuccessResponse(
                body=content, mimetype=Mimetype(type="text", subtype="plain")
            )

        self.registry["robots.txt"] = return_robots_txt

    def add(
        self, route: str
    ) -> Callable[[Callable[..., Response]], Callable[..., Response]]:
        def inner(func: Callable[..., Response]) -> Callable[..., Response]:

            @wraps(func)
            def wrapper(*args: tuple, **kwargs: dict) -> Response:
                arguments: dict[str, typing.Any] = {}
                signature = inspect.signature(func)
                for param in signature.parameters.values():
                    # Handle received user input parameter
                    if (
                        self._param_is_of_type(
                            param.annotation, (UserInput, SensitiveUserInput)
                        )
                        and "user_input" in kwargs
                        and type(kwargs["user_input"]) == str
                    ):
                        InputClass = (
                            UserInput
                            if self._param_is_of_type(param.annotation, (UserInput,))
                            else SensitiveUserInput
                        )
                        arguments[param.name] = InputClass(data=kwargs["user_input"])

                    # Handle missing required user input parameter
                    elif (
                        self._param_is_of_required_type(
                            param.annotation, (UserInput, SensitiveUserInput)
                        )
                        and "user_input" not in kwargs
                    ):
                        prompt = (
                            param.annotation.__metadata__[0]
                            if typing.get_origin(param.annotation) == typing.Annotated
                            else "User input requested"
                        )
                        return InputResponse(
                            code=InputStatusCode.BASIC_INPUT
                            if self._param_is_of_type(param.annotation, (UserInput,))
                            else InputStatusCode.SENSITIVE_INPUT,
                            prompt=prompt,
                        )

                    # Handle received client TLS certificate
                    if (
                        self._param_is_of_type(
                            param.annotation, (ClientTLSCertificate,)
                        )
                        and "client_tls_certificate" in kwargs
                        and type(kwargs["client_tls_certificate"]) == Certificate
                    ):
                        arguments[param.name] = ClientTLSCertificate(
                            certificate=kwargs["client_tls_certificate"]
                        )

                    # Handle missing required client TLS certificate
                    elif (
                        self._param_is_of_required_type(
                            param.annotation, (ClientTLSCertificate,)
                        )
                        and "client_tls_certificate" not in kwargs
                    ):
                        return ClientCertificateResponse(
                            error_msg="A certificate is required to access this resource"
                        )

                return func(**arguments)

            self.registry[route.strip("/*")] = wrapper

            return wrapper

        return inner

    @classmethod
    def _param_is_of_required_type(
        cls, annotation: typing.Any, match_class: tuple[type, ...]
    ):
        if annotation in match_class:
            return True

        if typing.get_origin(annotation) == typing.Annotated:
            for match in match_class:
                if match == typing.get_args(annotation)[0]:
                    return True

        return False

    @classmethod
    def _param_is_of_optional_type(
        cls, annotation: typing.Any, match_class: tuple[type, ...]
    ):
        if typing.get_origin(annotation) == typing.Union:
            for match in match_class:
                if any(t == match for t in typing.get_args(annotation)):
                    return True

        return False

    @classmethod
    def _param_is_of_type(cls, annotation: typing.Any, match_class: tuple[type, ...]):
        return cls._param_is_of_required_type(
            annotation, match_class
        ) or cls._param_is_of_optional_type(annotation, match_class)


def _get_mimetype_for_path(path: str) -> Mimetype | None:
    guessed_type = mimetypes.guess_file_type(path)[0]
    if guessed_type is None:
        return None
    else:
        m_type, s_type = guessed_type.split("/")
        return Mimetype(type=m_type, subtype=s_type)
