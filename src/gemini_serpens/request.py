from dataclasses import dataclass
from datetime import datetime
from urllib.parse import unquote

from cryptography.hazmat.primitives.hashes import SHA384
from cryptography.x509 import Certificate
from cryptography.x509.oid import NameOID


class UserInput:
    """Represents user input received in the query part of the request URL. The data is URL decoded and joined using CRLF.

    Attributes:
        data: The actual user input text that was received.
    """

    data: str

    def __init__(self, data: str) -> None:
        self.data = "\r\n".join(unquote(data).splitlines())


class SensitiveUserInput(UserInput):
    """Represents sensitive user input received in the query part of the request URL. The data is URL decoded and joined using CRLF.

    Attributes:
        data: The actual sensitive user input text that was received.
    """


class ClientTLSCertificate:
    """Represents a client TLS certificate, if attached to the request.

    Attributes:
        certificate: The raw cryptography.x509.Certificate object.
        common_name: The common name attached to the certificate. Should technically always be present. Note that this is arbitraty user input and should be treated as such.
        not_after: The expiration of the certificate. Should technically always be present.
        not_before: The date at which the certificate becomes valid. Should technically always be present.
        fingerprint: The SHA384 fingerprint of the certificate. Use this to identify the user.
    """

    certificate: Certificate
    common_name: str | None = None
    not_after: datetime | None = None
    not_before: datetime | None = None

    def __init__(self, certificate: Certificate) -> None:
        self.certificate = certificate

        att_value = certificate.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
        if len(att_value) > 0:
            self.common_name = str(att_value[0].value)

        self.not_before = certificate.not_valid_before_utc
        self.not_after = certificate.not_valid_after_utc

    @property
    def fingerprint(self) -> str:
        return self.certificate.fingerprint(SHA384()).hex()


@dataclass
class Hostname:
    """Represents the hostname portion of the Gemini URL present in the request.

    Attributes:
        name: The hostname.
    """

    name: str


@dataclass
class UrlPath:
    """Represents the path portion of the Gemini URL present in the request.

    Attributes:
        path: The path.
    """

    path: str


@dataclass
class PathParameters:
    """Contains all path parameters, keyed by the content of the curly braces.

    Attributes:
        params: A dictionnary containing the path parameters.
    """

    params: dict[str, str]
