import argparse
from enum import StrEnum, auto

from OpenSSL import crypto


class HashingAlgorithm(StrEnum):
    SHA256 = auto()
    SHA512 = auto()


def main() -> None:
    args = parse_arguments()
    generate_certificates(
        file_name=args.name,
        hostname=args.hostname,
        key_length=args.key_length,
        hashing_algorithm=args.hashing_algorithm,
        lifetime_in_seconds=args.lifetime * 24 * 60 * 60,
    )


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="generate-certificate",
        description="Generates self-signed certificate to be used by the Gemini server",
        epilog="Hack the planet!",
        suggest_on_error=True,
        color=True,
        allow_abbrev=True,
    )
    parser.add_argument(
        "-n",
        "--name",
        required=True,
        help="the name to give to generated files (<name>.crt and <name>.key)",
    )
    parser.add_argument(
        "--hostname",
        required=True,
        help="the DNS hostname of the server (e.g. mycapsule.hackerman.ca)",
    )
    parser.add_argument(
        "--key-length",
        choices={1024, 2048, 4096},
        default=4096,
        type=int,
        help="the length of the key to generate (default: %(default)s)",
    )
    parser.add_argument(
        "--hashing-algorithm",
        choices={HashingAlgorithm.SHA256, HashingAlgorithm.SHA512},
        default=HashingAlgorithm.SHA512,
        type=HashingAlgorithm,
        help="the hashing algorithm to use to sign the certificate (default: %(default)s)",
    )
    parser.add_argument(
        "-l",
        "--lifetime",
        required=True,
        type=int,
        help="the lifetime in days of the certificate",
    )
    return parser.parse_args()


def generate_certificates(
    file_name: str,
    hostname: str,
    key_length: int,
    hashing_algorithm: str,
    lifetime_in_seconds: int,
) -> None:
    k = crypto.PKey()
    k.generate_key(crypto.TYPE_RSA, key_length)

    cert = crypto.X509()
    cert.get_subject().CN = hostname
    cert.get_subject().subjectAltName = f"DNS:{hostname}"
    cert.gmtime_adj_notBefore(0)
    cert.gmtime_adj_notAfter(lifetime_in_seconds)
    cert.set_issuer(cert.get_subject())
    cert.set_pubkey(k)
    cert.sign(k, hashing_algorithm)

    with open(f"{file_name}.crt", "wb") as f:
        f.write(crypto.dump_certificate(crypto.FILETYPE_PEM, cert))

    with open(f"{file_name}.key", "wb") as f:
        f.write(crypto.dump_privatekey(crypto.FILETYPE_PEM, k))
