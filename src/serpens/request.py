from datetime import datetime
from enum import StrEnum, auto
from urllib.parse import unquote_plus

from cryptography.hazmat.primitives.hashes import SHA256, SHA512
from cryptography.x509 import Certificate
from cryptography.x509.oid import NameOID


class HashingAlgorithm(StrEnum):
    SHA256 = auto()
    SHA512 = auto()


class UserInput:
    data: str

    def __init__(self, data: str) -> None:
        self.data = "\r\n".join(unquote_plus(data).splitlines())


class SensitiveUserInput(UserInput):
    pass


class ClientTLSCertificate:
    certificate: Certificate
    signature_algorithm: str | None = None
    common_name: str | None = None
    not_after: datetime | None = None
    not_before: datetime | None = None
    email_address: str | None = None
    user_id: str | None = None
    domain: str | None = None
    organization: str | None = None
    country: str | None = None

    def __init__(self, certificate: Certificate) -> None:
        self.certificate = certificate
        if signature_algo := certificate.signature_hash_algorithm:
            self.signature_algorithm = signature_algo.name

        for attribute in [
            (NameOID.COMMON_NAME, "common_name"),
            (NameOID.EMAIL_ADDRESS, "email_address"),
            (NameOID.USER_ID, "user_id"),
            (NameOID.ORGANIZATION_NAME, "organization"),
            (NameOID.COUNTRY_NAME, "country"),
        ]:
            att_value = certificate.subject.get_attributes_for_oid(attribute[0])
            if len(att_value) > 0:
                setattr(self, attribute[1], att_value[0].value)

        domain_components = certificate.subject.get_attributes_for_oid(
            NameOID.DOMAIN_COMPONENT
        )
        if len(domain_components) > 0:
            self.domain = ".".join([str(i.value) for i in domain_components])

        self.not_before = certificate.not_valid_before_utc
        self.not_after = certificate.not_valid_after_utc

    def get_fingerprint(self, algorithm: HashingAlgorithm) -> str:
        return self.certificate.fingerprint(
            SHA512() if algorithm == HashingAlgorithm.SHA512 else SHA256()
        ).hex()
