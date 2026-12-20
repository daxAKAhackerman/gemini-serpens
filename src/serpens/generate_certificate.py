import argparse
import ipaddress
from datetime import UTC, datetime, timedelta

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


def main() -> None:
    args = parse_arguments()
    print(f"[-] Generating certificate for '{args.hostname}'...")
    generate_certificates(
        file_name=args.name,
        hostname=args.hostname,
        alt_names=set(args.alt_name),
        lifetime_in_days=args.lifetime,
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
        default="serpens",
        help="the name to give to generated files (<name>.crt and <name>.key) (default: %(default)s)",
    )
    parser.add_argument(
        "--hostname",
        required=True,
        help="the name of the server (IP or DNS) (e.g. mycapsule.hackerman.ca)",
    )
    parser.add_argument(
        "-a",
        "--alt-name",
        required=False,
        action="append",
        default=[],
        help="the subject alternative name (IP or DNS) to attach to the certificate (can be specified multiple times)",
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
    alt_names: set[str],
    lifetime_in_days: int,
) -> None:
    key = ec.generate_private_key(ec.SECP384R1())
    with open(f"{file_name}.key", "wb") as f:
        f.write(
            key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
    print(f"[+] Private key written to {file_name}.key")

    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(UTC))
        .not_valid_after(datetime.now(UTC) + timedelta(days=lifetime_in_days))
        .add_extension(get_san_value({hostname, *alt_names}), critical=False)
        .sign(key, hashes.SHA384())
    )

    with open(f"{file_name}.crt", "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    print(f"[+] Public key written to {file_name}.crt")


def get_san_value(names: set[str]) -> x509.SubjectAlternativeName:
    formatted_names: list[x509.DNSName | x509.IPAddress] = []
    for name in names:
        try:
            ip = ipaddress.ip_address(name)
            formatted_names.append(x509.IPAddress(ip))
        except ValueError:
            formatted_names.append(x509.DNSName(name))

    return x509.SubjectAlternativeName(formatted_names)
