from dataclasses import dataclass
from enum import IntEnum
from typing import Protocol

DEFAULT_MIMETYPE = "text/gemini"


class Response(Protocol):
    def assemble(self) -> bytes: ...


class SuccessStatusCode(IntEnum):
    GENERAL = 20


class PermfailStatusCode(IntEnum):
    GENERAL = 50
    NOT_FOUND = 51
    GONE = 52
    PROXY_REQUEST_REFUSED = 53
    BAD_REQUEST = 59


@dataclass
class PermfailResponse:
    code: PermfailStatusCode = PermfailStatusCode.GENERAL
    error_msg: str | None = None

    def assemble(self) -> bytes:
        response = str(self.code)
        if self.error_msg:
            response += f" {self.error_msg}"

        response += "\r\n"
        return response.encode()


@dataclass
class SuccessResponse:
    body: str
    code: SuccessStatusCode = SuccessStatusCode.GENERAL
    mimetype: str = DEFAULT_MIMETYPE

    def assemble(self) -> bytes:
        response = str(self.code) + " " + self.mimetype + "\r\n" + self.body
        return response.encode()
