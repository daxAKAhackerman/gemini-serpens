from dataclasses import dataclass, field
from enum import IntEnum
from typing import Protocol
from urllib.parse import urlsplit

from serpens.mimes import DEFAULT_MIMETYPE, Mimetype

type ResponseStatusCode = (
    InputStatusCode
    | SuccessStatusCode
    | RedirectionStatusCode
    | TemporaryFailureStatusCode
    | PermanentFailureStatusCode
    | ClientCertificateStatusCode
)


class Response(Protocol):
    @property
    def code(self) -> ResponseStatusCode: ...

    def assemble(self) -> bytes: ...


class InputStatusCode(IntEnum):
    """Represents the status codes used to request input to the user."""

    BASIC_INPUT = 10
    SENSITIVE_INPUT = 11


class SuccessStatusCode(IntEnum):
    """Represents the status codes used to send a response body to the user."""

    SUCCESS = 20


class RedirectionStatusCode(IntEnum):
    """Represents the status codes used redirect the user to another page."""

    TEMPORARY_REDIRECTION = 30
    PERMANENT_REDIRECTION = 31


class TemporaryFailureStatusCode(IntEnum):
    """Represents the status codes used to indicate a temporary failure of the application. The request might eventually succeed if the user retries."""

    UNSPECIFIED = 40
    SERVER_UNAVAILABLE = 41
    CGI_ERROR = 42
    PROXY_ERROR = 43
    SLOW_DOWN = 44


class PermanentFailureStatusCode(IntEnum):
    """Represents the status codes used to indicate a permanent failure of the application. The request will not succeed even if the user retries."""

    GENERAL = 50
    NOT_FOUND = 51
    GONE = 52
    PROXY_REQUEST_REFUSED = 53
    BAD_REQUEST = 59


class ClientCertificateStatusCode(IntEnum):
    """Represents the status codes used to inform the user that a client TLS certificate is required to access this resource."""

    REQUIRED = 60
    NOT_AUTHORIZED = 61
    NOT_VALID = 62


@dataclass
class InputResponse:
    """Represents a response that asks the user for input. The prompt goes through a minimal sanitizing function.

    Args:
        prompt: What to ask the user for.
        code: Which type of input response to send. Defaults to a basic input.
    """

    prompt: str
    code: InputStatusCode = InputStatusCode.BASIC_INPUT

    def assemble(self) -> bytes:
        """Renders the response to bytes to be returned by an endpoint function.

        Returns:
            The response as bytes.
        """
        response = str(self.code) + " " + _sanitize_meta(self.prompt) + "\r\n"
        return response.encode()


@dataclass
class SuccessResponse:
    """Represents a response to return content to the user. The mimetype goes through a minimal sanitizing function, as does the body.

    Args:
        body: The actual content of the response.
        code: Which type of success response to send. Defaults to a success response.
        mimetype: What mimetype will be used to identify the content. Defaults to text/gemini.
    """

    body: str
    code: SuccessStatusCode = SuccessStatusCode.SUCCESS
    mimetype: Mimetype = field(default_factory=lambda: DEFAULT_MIMETYPE)

    def assemble(self) -> bytes:
        """Renders the response to bytes to be returned by an endpoint function.

        Returns:
            The response as bytes.
        """
        response = (
            str(self.code)
            + " "
            + _sanitize_meta(str(self.mimetype))
            + "\r\n"
            + self.body.lstrip("\ufeff")
        )
        return response.encode()


class RedirectionResponse:
    uri_reference: str
    code: RedirectionStatusCode

    def __init__(
        self,
        uri_reference: str,
        code: RedirectionStatusCode = RedirectionStatusCode.TEMPORARY_REDIRECTION,
    ) -> None:
        """Represents a response to redirect the user to another page. The uri goes through a minimal sanitizing function.

        Args:
            uri_reference: The place to redirect the user to. Can be relative or absolute. If a query or fragment is present, they will be removed, as per spec.
            code: Which type of redirect response to send. Defaults to a temporary redirection.
        """
        self.code = code
        self.uri_reference = (
            urlsplit(uri_reference)._replace(query="", fragment="").geturl()
        ) or "/"

    def assemble(self) -> bytes:
        """Renders the response to bytes to be returned by an endpoint function.

        Returns:
            The response as bytes.
        """
        response = str(self.code) + " " + _sanitize_meta(self.uri_reference) + "\r\n"
        return response.encode()


@dataclass
class TemporaryFailureResponse:
    """Represents a response to indicate a temporary failure to the user. The error message goes through a minimal sanitizing function.

    Args:
        code: Which type of temporary failure response to send. Defaults to an unspecified failure response.
        error_msg: An optional error message to be displayed to the user.
    """

    code: TemporaryFailureStatusCode = TemporaryFailureStatusCode.UNSPECIFIED
    error_msg: str | None = None

    def assemble(self) -> bytes:
        """Renders the response to bytes to be returned by an endpoint function.

        Returns:
            The response as bytes.
        """
        response = str(self.code)
        if self.error_msg:
            response += f" {_sanitize_meta(self.error_msg)}"

        response += "\r\n"
        return response.encode()


@dataclass
class PermanentFailureResponse:
    """Represents a response to indicate a permanent failure to the user. The error message goes through a minimal sanitizing function.

    Args:
        code: Which type of permanent failure response to send. Defaults to a general failure response.
        error_msg: An optional error message to be displayed to the user.
    """

    code: PermanentFailureStatusCode = PermanentFailureStatusCode.GENERAL
    error_msg: str | None = None

    def assemble(self) -> bytes:
        """Renders the response to bytes to be returned by an endpoint function.

        Returns:
            The response as bytes.
        """
        response = str(self.code)
        if self.error_msg:
            response += f" {_sanitize_meta(self.error_msg)}"

        response += "\r\n"
        return response.encode()


@dataclass
class ClientCertificateResponse:
    """Represents a response to request a client TLS certificate from the user. The error message goes through a minimal sanitizing function.

    Args:
        code: Which type of client certificate response to send. Defaults to a simple request for certificate.
        error_msg: An optional error message to be displayed to the user.
    """

    code: ClientCertificateStatusCode = ClientCertificateStatusCode.REQUIRED
    error_msg: str | None = None

    def assemble(self) -> bytes:
        """Renders the response to bytes to be returned by an endpoint function.

        Returns:
            The response as bytes.
        """
        response = str(self.code)
        if self.error_msg:
            response += f" {_sanitize_meta(self.error_msg)}"

        response += "\r\n"
        return response.encode()


class GeminiException(Exception):
    code: PermanentFailureStatusCode
    error_msg: str | None = None

    def __init__(
        self,
        code: PermanentFailureStatusCode = PermanentFailureStatusCode.GENERAL,
        error_msg: str | None = None,
        *args: tuple,
        **kwargs: dict,
    ) -> None:
        """Raising a this exception anywhere in an application route an letting it bubble up will return a permanent failure response to the user. Use this to easily convey errors when in a deeply nested context.

        Args:
            code: Which type of permanent failure response to send. Defaults to a general failure response.
            error_msg: An optional error message to be displayed to the user.
        """
        self.code = code
        self.error_msg = error_msg

        super().__init__(*args, **kwargs)

    @property
    def response(self) -> PermanentFailureResponse:
        return PermanentFailureResponse(code=self.code, error_msg=self.error_msg)


def _sanitize_meta(meta: str) -> str:
    meta = meta.lstrip("\ufeff")
    if len(meta) > 1024:
        meta = meta[0:1024]
    return meta
