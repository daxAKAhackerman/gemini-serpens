import socket
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

from OpenSSL import SSL, crypto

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
    certificate_is_valid: bool = False

    def __init__(self) -> None:
        self.context = SSL.Context(SSL.TLS_SERVER_METHOD)
        self.context.use_certificate_file("example.crt")
        self.context.use_privatekey_file("example.key")
        self.context.set_verify(SSL.VERIFY_PEER, self._callback_func)
        self.context.set_min_proto_version(SSL.TLS1_2_VERSION)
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
        if preverify_ok == 1 or (errdepth == 0 and errnum == 18):
            self.certificate_is_valid = True
        else:
            self.certificate_is_valid = False

        return True

    def mount(self, router: Router, path: str = "") -> None:
        path = path.strip("/")
        for route, func in router.registry.items():
            if path:
                self.registry[path + "/" + route] = func
            else:
                self.registry[route] = func

    def run(self) -> None:
        self.directory_routes = {i for i in self.registry if i.endswith("/*")}

        bindsocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        bindsocket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        bindsocket.bind(("127.0.0.1", 1965))
        bindsocket.listen(5)

        tls_sock = SSL.Connection(self.context, bindsocket)
        try:
            while True:
                conn, _addr = tls_sock.accept()
                try:
                    conn.do_handshake()
                    client_tls_cert = conn.get_peer_certificate()

                    if (
                        client_tls_cert is not None
                        and self.certificate_is_valid is False
                    ):
                        conn.sendall(
                            ClientCertificateResponse(
                                code=ClientCertificateStatusCode.NOT_VALID
                            ).assemble()
                        )
                        continue

                    data = conn.recv(1024)

                    url = urlsplit(data.decode().strip())
                    path = url.path.strip("/")

                    arguments: dict[str, Any] = {}
                    if url.query:
                        arguments["user_input"] = url.query
                    if client_tls_cert is not None:
                        arguments["client_tls_certificate"] = client_tls_cert

                    response = PermanentFailureResponse(
                        code=PermanentFailureStatusCode.NOT_FOUND
                    )

                    if path in self.registry:
                        try:
                            response = self.registry[path](**arguments)
                        except GeminiException as e:
                            response = e.response
                    else:
                        for directory_route in self.directory_routes:
                            if path.startswith(directory_route.rstrip("/*")):
                                response = self.registry[directory_route](
                                    path=path.replace(directory_route.rstrip("*"), "")
                                )

                    conn.sendall(response.assemble())
                finally:
                    conn.shutdown()
                    conn.close()
        finally:
            tls_sock.shutdown()
            tls_sock.close()
