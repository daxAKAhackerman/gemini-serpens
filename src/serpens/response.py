from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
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
    BASIC_INPUT = 10
    SENSITIVE_INPUT = 11


class SuccessStatusCode(IntEnum):
    SUCCESS = 20


class RedirectionStatusCode(IntEnum):
    TEMPORARY_REDIRECTION = 30
    PERMANENT_REDIRECTION = 31


class TemporaryFailureStatusCode(IntEnum):
    UNSPECIFIED = 40
    SERVER_UNAVAILABLE = 41
    CGI_ERROR = 42
    PROXY_ERROR = 43
    SLOW_DOWN = 44


class PermanentFailureStatusCode(IntEnum):
    GENERAL = 50
    NOT_FOUND = 51
    GONE = 52
    PROXY_REQUEST_REFUSED = 53
    BAD_REQUEST = 59


class ClientCertificateStatusCode(IntEnum):
    REQUIRED = 60
    NOT_AUTHORIZED = 61
    NOT_VALID = 62


class VirtualUserAgent(StrEnum):
    ARCHIVING_CRAWLER = "archiver"
    INDEXING_CRAWLER = "indexer"
    RESEARCH_CRAWLER = "researcher"
    WEB_PROXY = "webproxy"
    ALL = "*"


@dataclass
class InputResponse:
    prompt: str
    code: InputStatusCode = InputStatusCode.BASIC_INPUT

    def assemble(self) -> bytes:
        response = str(self.code) + " " + _sanitize_meta(self.prompt) + "\r\n"
        return response.encode()


@dataclass
class SuccessResponse:
    body: str
    code: SuccessStatusCode = SuccessStatusCode.SUCCESS
    mimetype: Mimetype = field(default_factory=lambda: DEFAULT_MIMETYPE)

    def assemble(self) -> bytes:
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
        self.code = code
        self.uri_reference = (
            urlsplit(uri_reference)._replace(query="", fragment="").geturl()
        ) or "/"

    def assemble(self) -> bytes:
        response = str(self.code) + " " + _sanitize_meta(self.uri_reference) + "\r\n"
        return response.encode()


@dataclass
class TemporaryFailureResponse:
    code: TemporaryFailureStatusCode = TemporaryFailureStatusCode.UNSPECIFIED
    error_msg: str | None = None

    def assemble(self) -> bytes:
        response = str(self.code)
        if self.error_msg:
            response += f" {_sanitize_meta(self.error_msg)}"

        response += "\r\n"
        return response.encode()


@dataclass
class PermanentFailureResponse:
    code: PermanentFailureStatusCode = PermanentFailureStatusCode.GENERAL
    error_msg: str | None = None

    def assemble(self) -> bytes:
        response = str(self.code)
        if self.error_msg:
            response += f" {_sanitize_meta(self.error_msg)}"

        response += "\r\n"
        return response.encode()


@dataclass
class ClientCertificateResponse:
    code: ClientCertificateStatusCode = ClientCertificateStatusCode.REQUIRED
    error_msg: str | None = None

    def assemble(self) -> bytes:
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
        self.code = code
        self.error_msg = error_msg

        super().__init__(*args, **kwargs)

    @property
    def response(self) -> PermanentFailureResponse:
        return PermanentFailureResponse(code=self.code, error_msg=self.error_msg)


@dataclass
class RobotsTxtEntry:
    user_agent: VirtualUserAgent
    paths: list[str]


def _sanitize_meta(meta: str) -> str:
    meta = meta.lstrip("\ufeff")
    if len(meta) > 1024:
        meta = meta[0:1024]
    return meta
