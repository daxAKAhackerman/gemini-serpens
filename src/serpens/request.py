from datetime import datetime
from urllib.parse import unquote

from cryptography.hazmat.primitives.hashes import SHA384
from cryptography.x509 import Certificate
from cryptography.x509.oid import NameOID


class UserInput:
    data: str

    def __init__(self, data: str) -> None:
        self.data = "\r\n".join(unquote(data).splitlines())


class SensitiveUserInput(UserInput):
    pass


class ClientTLSCertificate:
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
