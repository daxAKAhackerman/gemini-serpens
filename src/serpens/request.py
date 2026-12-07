from datetime import UTC, datetime
from urllib.parse import unquote_plus

from OpenSSL import crypto


class UserInput:
    data: str

    def __init__(self, data: str) -> None:
        self.data = "\r\n".join(unquote_plus(data).splitlines())


class SensitiveUserInput(UserInput):
    pass


class ClientTLSCertificate:
    certificate: crypto.X509
    fingerprint: str
    signature_algorithm: str
    common_name: str | None = None
    not_after: datetime | None = None
    not_before: datetime | None = None
    email_address: str | None = None
    user_id: str | None = None
    domain: str | None = None
    organization: str | None = None
    country: str | None = None

    def __init__(self, certificate: crypto.X509) -> None:
        self.certificate = certificate
        self.fingerprint = (
            certificate.digest("sha256").decode().lower().replace(":", "")
        )
        self.signature_algorithm = certificate.get_signature_algorithm().decode()

        domain_parts: list[str] = []
        for component in certificate.get_subject().get_components():
            match component[0]:
                case b"CN":
                    self.common_name = component[1].decode()
                case b"emailAddress":
                    self.email_address = component[1].decode()
                case b"UID":
                    self.user_id = component[1].decode()
                case b"DC":
                    domain_parts.append(component[1].decode())
                case b"O":
                    self.organization = component[1].decode()
                case b"C":
                    self.country = component[1].decode()

        if len(domain_parts) > 0:
            self.domain = ".".join(domain_parts)

        if not_after := certificate.get_notAfter():
            self.not_after = datetime.strptime(
                not_after.decode(), "%Y%m%d%H%M%SZ"
            ).replace(tzinfo=UTC)

        if not_before := certificate.get_notBefore():
            self.not_before = datetime.strptime(
                not_before.decode(), "%Y%m%d%H%M%SZ"
            ).replace(tzinfo=UTC)
