import inspect
import mimetypes
import pathlib
import re
import sys
import typing
from collections.abc import Callable
from functools import wraps

from cryptography.x509 import Certificate

from gemini_serpens.logging import get_logger
from gemini_serpens.mimetype import DEFAULT_MIMETYPE, Mimetype
from gemini_serpens.request import (
    ClientTLSCertificate,
    Hostname,
    PathParameters,
    SensitiveUserInput,
    UrlPath,
    UserInput,
)
from gemini_serpens.response import (
    ClientCertificateResponse,
    InputResponse,
    InputStatusCode,
    PermanentFailureResponse,
    PermanentFailureStatusCode,
    Response,
    SuccessResponse,
)


class Router:
    registry: dict[str, Callable[..., Response]]

    def __init__(self) -> None:
        """Logically groups Gemini endpoints together. These can then be mounted on the server (with or without a path prefix) so that they can be served when requested by the user."""
        self.registry = {}

    def add(
        self, route: str
    ) -> Callable[[Callable[..., Response]], Callable[..., Response]]:
        """Use this as a decorator to endpoint functions. Each endpoint function will be registered to the specified URL to be accessed by the user.

        Args:
            route: The path that the user must request to access this resource.
        """

        def inner(func: Callable[..., Response]) -> Callable[..., Response]:

            @wraps(func)
            def wrapper(*args: tuple, **kwargs: dict) -> Response:
                arguments: dict[str, typing.Any] = {}
                signature = inspect.signature(func)
                for param in signature.parameters.values():
                    param_is_user_input = self._param_is_of_type(
                        param.annotation, UserInput
                    )
                    param_is_sensitive_user_input = self._param_is_of_type(
                        param.annotation, SensitiveUserInput
                    )
                    param_is_client_tls_certificate = self._param_is_of_type(
                        param.annotation, ClientTLSCertificate
                    )
                    param_is_hostname = self._param_is_of_type(
                        param.annotation, Hostname
                    )
                    param_is_url_path = self._param_is_of_type(
                        param.annotation, UrlPath
                    )
                    param_is_path_parameters = self._param_is_of_type(
                        param.annotation, PathParameters
                    )

                    if param_is_user_input or param_is_sensitive_user_input:
                        # Handle received user input parameter
                        if "user_input" in kwargs and type(kwargs["user_input"]) == str:
                            InputClass = (
                                UserInput if param_is_user_input else SensitiveUserInput
                            )
                            arguments[param.name] = InputClass(
                                data=kwargs["user_input"]
                            )

                        # Handle missing required user input parameter
                        elif (
                            self._param_is_of_required_type(param.annotation, UserInput)
                            or self._param_is_of_required_type(
                                param.annotation, SensitiveUserInput
                            )
                        ) and "user_input" not in kwargs:
                            prompt = (
                                param.annotation.__metadata__[0]
                                if typing.get_origin(param.annotation)
                                == typing.Annotated
                                else "User input requested"
                            )
                            return InputResponse(
                                code=InputStatusCode.BASIC_INPUT
                                if param_is_user_input
                                else InputStatusCode.SENSITIVE_INPUT,
                                prompt=prompt,
                            )

                    elif param_is_client_tls_certificate:
                        # Handle received client TLS certificate
                        if (
                            "client_tls_certificate" in kwargs
                            and type(kwargs["client_tls_certificate"]) == Certificate
                        ):
                            arguments[param.name] = ClientTLSCertificate(
                                certificate=kwargs["client_tls_certificate"]
                            )

                        # Handle missing required client TLS certificate
                        elif (
                            self._param_is_of_required_type(
                                param.annotation, ClientTLSCertificate
                            )
                            and "client_tls_certificate" not in kwargs
                        ):
                            error_msg = (
                                param.annotation.__metadata__[0]
                                if typing.get_origin(param.annotation)
                                == typing.Annotated
                                else "A certificate is required to access this resource"
                            )
                            return ClientCertificateResponse(error_msg=error_msg)

                    elif (
                        param_is_path_parameters
                        and "regex" in kwargs
                        and type(kwargs["regex"]) == re.Pattern
                        and "path" in kwargs
                        and type(kwargs["path"]) == str
                    ):
                        # Handle path parameters
                        re_match = re.match(kwargs["regex"], kwargs["path"])
                        if re_match:
                            arguments[param.name] = PathParameters(
                                params=re_match.groupdict()
                            )
                    elif (
                        param_is_hostname
                        and "hostname" in kwargs
                        and type(kwargs["hostname"]) == str
                    ):
                        # Handle hostname (which is always present in the kwargs)
                        arguments[param.name] = Hostname(name=kwargs["hostname"])
                    elif (
                        param_is_url_path
                        and "path" in kwargs
                        and type(kwargs["path"]) == str
                    ):
                        # Handle path (which is always present in the kwargs)
                        arguments[param.name] = UrlPath(path=kwargs["path"])

                return func(**arguments)

            self.registry[route.strip("/*")] = wrapper

            return wrapper

        return inner

    def add_static(
        self, route: str, path: str, mimetype: Mimetype | None = None
    ) -> None:
        """While the 'add' method allows to bind a function to a route, the 'add_static' method allows to serve static content from disk. This can be a single file, or a directory. The latter will apply sanitization and validations on the requested path to prevent path traversal.

        Args:
            route: The path that the user must request to access this resource. When the 'path' argument is a directory, this route will act as a prefix.
            path: The path to the file or directory which should be served to the user.
            mimetype: When specified, this mimetype will be sent for all files served by this route. When unspecified, will try to guess the mimetype based on the file extension. If the mimetype cannot be guessed, it will fallback to text/gemini.
        """
        resolved_path = pathlib.Path(path).resolve()

        if resolved_path.is_dir():

            def return_static_file_from_dir(
                *args: tuple, **kwargs: dict
            ) -> PermanentFailureResponse | SuccessResponse:
                if (
                    "path" not in kwargs
                    or "\x00" in kwargs["path"]
                    or not isinstance(kwargs["path"], str)
                ):
                    return PermanentFailureResponse(
                        code=PermanentFailureStatusCode.BAD_REQUEST
                    )

                file_path = (resolved_path / kwargs["path"]).resolve()

                if not file_path.is_relative_to(resolved_path):
                    return PermanentFailureResponse(
                        code=PermanentFailureStatusCode.NOT_FOUND
                    )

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
                        or self._get_mimetype_for_path(str(file_path))
                        or DEFAULT_MIMETYPE,
                    )

            self.registry[route.strip("/*") + "/*"] = return_static_file_from_dir

        elif resolved_path.is_file():

            def return_static_file(*args: tuple, **kwargs: dict) -> SuccessResponse:
                with open(resolved_path, "r") as f:
                    return SuccessResponse(
                        body=f.read(),
                        mimetype=mimetype
                        or self._get_mimetype_for_path(str(resolved_path))
                        or DEFAULT_MIMETYPE,
                    )

            self.registry[route.strip("/*")] = return_static_file

        else:
            get_logger().error(
                f"Could not register static route '{route}': file or directory '{resolved_path}' not found"
            )
            sys.exit(1)

    @classmethod
    def _param_is_of_type(cls, annotation: typing.Any, match_class: type):
        return cls._param_is_of_required_type(
            annotation, match_class
        ) or cls._param_is_of_optional_type(annotation, match_class)

    @classmethod
    def _param_is_of_required_type(cls, annotation: typing.Any, match_class: type):
        if annotation == match_class:
            return True

        return (
            typing.get_origin(annotation) == typing.Annotated
            and match_class == typing.get_args(annotation)[0]
        )

    @classmethod
    def _param_is_of_optional_type(cls, annotation: typing.Any, match_class: type):
        return typing.get_origin(annotation) == typing.Union and any(
            t == match_class for t in typing.get_args(annotation)
        )

    @staticmethod
    def _get_mimetype_for_path(path: str) -> Mimetype | None:
        guessed_type = mimetypes.guess_file_type(path)[0]
        if guessed_type is None:
            return None
        else:
            m_type, s_type = guessed_type.split("/")
            return Mimetype(type=m_type, subtype=s_type)
