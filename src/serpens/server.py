import ipaddress
import logging
import socket
import sys
import threading
from collections.abc import Callable
from logging import Logger
from typing import Any
from urllib.parse import urlsplit

from OpenSSL import SSL, crypto

from serpens.logging import get_formatted_request_log, get_logger, set_log_level
from serpens.response import (
    ClientCertificateResponse,
    ClientCertificateStatusCode,
    GeminiException,
    PermanentFailureResponse,
    PermanentFailureStatusCode,
    Response,
)
from serpens.route import Router


class SerpensServer:
    context: SSL.Context
    registry: dict[str, Callable[..., Response]]
    directory_routes: set[str]
    ip: str
    port: int
    logger: Logger

    def __init__(
        self,
        ip: str = "127.0.0.1",
        port: int = 1965,
        certificate_path: str = "serpens.crt",
        key_path: str = "serpens.key",
        log_level: int = logging.INFO,
    ) -> None:
        set_log_level(log_level)
        self.logger = get_logger()
        self.ip = ip
        self.port = int(port)
        self.context = SSL.Context(SSL.TLS_SERVER_METHOD)
        try:
            self.context.use_certificate_file(certificate_path)
        except SSL.Error:
            self.logger.error(f"Unable to read certificate '{certificate_path}'")
            sys.exit(1)
        try:
            self.context.use_privatekey_file(key_path)
        except SSL.Error:
            self.logger.error(f"Unable to read key '{key_path}'")
            sys.exit(1)
        self.context.set_verify(SSL.VERIFY_PEER, self._callback_func)
        self.context.set_min_proto_version(SSL.TLS1_3_VERSION)
        self.registry = {}
        self.directory_routes = set()

    def _callback_func(
        self,
        conn: SSL.Connection,
        x509: crypto.X509,
        errnum: int,
        errdepth: int,
        preverify_ok: int,
    ) -> bool:
        if getattr(conn, "is_valid", None) is False:
            return True

        if preverify_ok == 1 or (errdepth == 0 and errnum == 18):
            conn.is_valid = True  # type: ignore
        else:
            conn.is_valid = False  # type: ignore

        return True

    def mount(self, router: Router, path: str = "") -> None:
        path = path.strip("/")
        for route, func in router.registry.items():
            if path:
                if route == "robots.txt":
                    self.logger.warning(
                        f"robots.txt mounted under path '{path}/'. It should normally be mounted without a path to be read by bots."
                    )
                self.registry[path + "/" + route] = func
            else:
                self.registry[route] = func

    def run(self) -> None:
        self.logger.info(f"Starting Serpens server on {self.ip}:{self.port}...")
        self.directory_routes = {i for i in self.registry if i.endswith("/*")}

        bindsocket = socket.socket()
        bindsocket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            bindsocket.bind((self.ip, self.port))
        except OSError, OverflowError:
            self.logger.error(f"Cannot bind socket on {self.ip}:{self.port}")
            sys.exit(1)
        bindsocket.listen()

        tls_sock = SSL.Connection(self.context, bindsocket)
        try:
            self.logger.info("Serpens server is ready to accept connections!")
            while True:
                conn, addr = tls_sock.accept()
                threading.Thread(
                    target=self._handle_connection, kwargs={"conn": conn, "addr": addr}
                ).start()
        except KeyboardInterrupt:
            self.logger.info("Exiting...")
        finally:
            try:
                tls_sock.shutdown()
                tls_sock.close()
            except SSL.Error:
                pass

    def _path_in_directory_route(self, path: str) -> str | None:
        for directory_route in self.directory_routes:
            if path.startswith(directory_route.rstrip("/*")):
                return directory_route

    def _handle_connection(self, conn: SSL.Connection, addr: tuple[str, int]) -> None:
        try:
            try:
                conn.do_handshake()
            except SSL.SysCallError:
                return
            except SSL.Error:
                self.logger.warning("An error occured while doing the TLS handshake")
                return

            client_tls_cert = conn.get_peer_certificate()

            if (
                client_tls_cert is not None
                and getattr(conn, "is_valid", False) is False
            ):
                self.logger.debug(
                    f"Received an invalid certificate from {addr[0]}:{addr[1]}"
                )
                self.logger.debug(
                    get_formatted_request_log(
                        response_status=ClientCertificateStatusCode.NOT_VALID,
                        certificate=True,
                    )
                )
                conn.sendall(
                    ClientCertificateResponse(
                        code=ClientCertificateStatusCode.NOT_VALID,
                        error_msg="The certificate is invalid and could not be processed",
                    ).assemble()
                )
                return

            try:
                data = conn.recv(1027)
            except SSL.SysCallError:
                return
            data = data.splitlines()[0]
            url = urlsplit(data.decode(errors="replace").strip())

            if url.hostname:
                try:
                    ipaddress.ip_address(url.hostname)
                    self.logger.debug(
                        "A request was received with an IP address in the URI authority section. Client should be instructed to use a DNS name instead."
                    )
                except ValueError:
                    pass

            path = url.path.strip("/")

            arguments: dict[str, Any] = {}
            if url.query:
                arguments["user_input"] = url.query
            if client_tls_cert is not None:
                arguments["client_tls_certificate"] = client_tls_cert.to_cryptography()

            if len(data) >= 1027:
                self.logger.debug("Received a URI that is too long")
                response = PermanentFailureResponse(
                    code=PermanentFailureStatusCode.BAD_REQUEST
                )
            elif url.username or url.password or url.fragment:
                self.logger.debug("Received a URI containing user info or fragment")
                response = PermanentFailureResponse(
                    code=PermanentFailureStatusCode.BAD_REQUEST
                )
            elif path in self.registry:
                try:
                    response = self.registry[path](**arguments)
                except GeminiException as e:
                    response = e.response
            elif directory_route := self._path_in_directory_route(path):
                response = self.registry[directory_route](
                    path=path.replace(directory_route.rstrip("/*"), "").lstrip("/")
                )
            else:
                response = PermanentFailureResponse(
                    code=PermanentFailureStatusCode.NOT_FOUND
                )

            self.logger.debug(
                get_formatted_request_log(
                    response_status=response.code,
                    path=path,
                    query=bool(url.query),
                    certificate=bool(client_tls_cert),
                )
            )
            conn.sendall(response.assemble())
        finally:
            try:
                conn.shutdown()
                conn.close()
            except SSL.Error:
                pass
