import logging
import pathlib
import re
import socket
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from logging import Logger
from typing import Any
from urllib.parse import urlsplit

from OpenSSL import SSL, crypto

from gemini_serpens.logging import get_formatted_request_log, get_logger, set_log_level
from gemini_serpens.response import (
    ClientCertificateResponse,
    ClientCertificateStatusCode,
    GeminiException,
    PermanentFailureResponse,
    PermanentFailureStatusCode,
    Response,
)
from gemini_serpens.route import Router
from gemini_serpens.worker import STOP_TASK, TaskRegistry, WorkerManager


@dataclass
class VirtualHost:
    routes: dict[str, Callable[..., Response]] = field(default_factory=dict)
    directory_routes: set[str] = field(default_factory=set)
    parametrized_routes: dict[str, re.Pattern] = field(default_factory=dict)


@dataclass
class Registry:
    vhosts: dict[str, VirtualHost] = field(default_factory=dict)


class SerpensServer:
    context: SSL.Context
    registry: Registry
    ip: str
    port: int
    logger: Logger
    worker_manager: WorkerManager
    worker_count: int
    worker_polling_rate: int
    worker_threads: list[threading.Thread]

    def __init__(
        self,
        ip: str = "127.0.0.1",
        port: int = 1965,
        certificate_path: str = "serpens.crt",
        key_path: str = "serpens.key",
        log_level: int = logging.INFO,
        worker_count: int = 1,
        worker_polling_rate: int = 1,
    ) -> None:
        """Used to serve a Gemini application. The Serpens server holds all routes and function that will be used to send content to the user.

        Args:
            ip: The IP address to listen on. Defaults to 127.0.0.1.
            port: The port to listen on. Defaults to 1965.
            certificate_path: The path to the server certificate file. Defaults to 'serpens.crt'. This can be generated with the 'generate-certificate' utility packaged with Serpens.
            key_path: The path to the server key file. Defaults to 'serpens.key'. This can be generated with the 'generate-certificate' utility packaged with Serpens.
            log_level: By default, will only log warnings and general information (INFO). Set to DEBUG to log a line for each request received.
            worker_count: The number of worker threads to start, if any tasks are registered. Defaults to 1.
            worker_polling_rate: The number of seconds that worker threads will sleep when there is no task in the queue. Defaults to 1.
        """

        set_log_level(log_level)
        self.logger = get_logger()
        self.ip = ip
        self.port = int(port)
        self.context = SSL.Context(SSL.TLS_SERVER_METHOD)
        try:
            self.context.use_certificate_file(certificate_path)
        except SSL.Error:
            self.logger.error(
                f"Unable to read certificate '{pathlib.Path(certificate_path).resolve()}'"
            )
            sys.exit(1)
        try:
            self.context.use_privatekey_file(key_path)
        except SSL.Error:
            self.logger.error(
                f"Unable to read key '{pathlib.Path(key_path).resolve()}'"
            )
            sys.exit(1)
        self.context.set_verify(SSL.VERIFY_PEER, self._callback_func)
        self.context.set_min_proto_version(SSL.TLS1_3_VERSION)
        self.registry = Registry()
        self.registry.vhosts["*"] = VirtualHost()
        self.worker_manager = WorkerManager()
        self.worker_count = worker_count
        self.worker_polling_rate = worker_polling_rate
        self.worker_threads = []

    @staticmethod
    def _callback_func(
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
            conn.error_code = errnum  # type: ignore

        return True

    def mount(self, router: Router, path: str = "", vhost: str = "*") -> None:
        """Mounts a router on the server. All paths contained in the router will become available in the app.

        Args:
            router: The router to mount on the app.
            path: A prefix to add to all paths contained within the router.
            vhost: The virtual host on which to mount the router. By default, paths are mounted on the "*" virtual host and are therefore available through any hostname that are not explicitly registered.
        """

        if vhost not in self.registry.vhosts:
            self.logger.error(
                f"Tried to mount router on non-existing '{vhost}' vhost. Did you call 'add_vhost' before mounting?"
            )
            sys.exit(1)

        path = path.strip("/")
        for route, func in router.registry.items():
            if path:
                self.registry.vhosts[vhost].routes[f"{path}/{route}".rstrip("/")] = func
            else:
                self.registry.vhosts[vhost].routes[route] = func

    def register_tasks(self, task_registry: TaskRegistry) -> None:
        """Registers a group of tasks on the server so that they can be invoked using the 'dispatch' method from the WorkerManager class.

        Args:
            task_registry: The task registry that contains the tasks that will be added to the server.
        """
        self.worker_manager._registry.update(task_registry._registry)

    def run(self) -> None:
        """Starts the Gemini server."""
        self.logger.info(f"Starting Serpens server on {self.ip}:{self.port}...")

        for vhost in self.registry.vhosts:
            self.registry.vhosts[vhost].directory_routes = {
                i for i in self.registry.vhosts[vhost].routes if i.endswith("/*")
            }
            for route in self.registry.vhosts[vhost].routes:
                if re.search(r"{[\w-]+?}", route):
                    raw_regex = re.sub(r"{([\w-]+?)}", r"(?P<\1>[\\w-]+)", route)
                    raw_regex = f"^{raw_regex}$"
                    self.registry.vhosts[vhost].parametrized_routes[route] = re.compile(
                        raw_regex
                    )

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
            if self.worker_manager._registry:
                self.logger.info(f"Starting {self.worker_count} worker thread(s)...")
                for _i in range(self.worker_count):
                    t = threading.Thread(
                        target=self.worker_manager._run,
                        daemon=True,
                        kwargs={"poll_interval": self.worker_polling_rate},
                    )
                    self.worker_threads.append(t)
                    t.start()
            self.logger.info("Serpens server is ready to accept connections!")
            while True:
                conn, addr = tls_sock.accept()
                threading.Thread(
                    target=self._handle_connection, kwargs={"conn": conn, "addr": addr}
                ).start()
        except KeyboardInterrupt:
            if self.worker_threads:
                self.logger.info(
                    f"Gracefully stopping worker threads, estimated time is {self.worker_polling_rate} second(s). Hit CTRL-C again to force quit..."
                )
                for _i in range(len(self.worker_threads)):
                    self.worker_manager._worker_queue.put(block=False, item=STOP_TASK)
                for t in self.worker_threads:
                    try:
                        t.join()
                    except KeyboardInterrupt:
                        break
            self.logger.info("Exiting...")
        finally:
            try:
                tls_sock.shutdown()
                tls_sock.close()
            except SSL.Error:
                pass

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
                    f"Received an invalid certificate from {addr[0]}:{addr[1]} (OpennSSL errnum: {getattr(conn, 'error_code', 'unknown')})"
                )
                response = ClientCertificateResponse(
                    code=ClientCertificateStatusCode.NOT_VALID,
                    error_msg=f"The certificate is invalid (OpenSSL errnum: {getattr(conn, 'error_code', 'unknown')})",
                )
                response_bytes = response.assemble()

                self.logger.debug(
                    get_formatted_request_log(
                        response_status=response.code,
                        size=len(response_bytes),
                        certificate=True,
                    )
                )
                conn.sendall(response_bytes)
                return

            try:
                raw_data = conn.recv(1027)
            except SSL.SysCallError:
                return
            try:
                data = raw_data.splitlines()[0]
                url = urlsplit(data.decode().strip())
            except UnicodeDecodeError:
                self.logger.debug("Received a request containing non UTF-8 bytes")
                response = PermanentFailureResponse(
                    code=PermanentFailureStatusCode.BAD_REQUEST
                )
                response_bytes = response.assemble()

                self.logger.debug(
                    get_formatted_request_log(
                        response_status=response.code,
                        size=len(response_bytes),
                        certificate=client_tls_cert is not None,
                    )
                )
                conn.sendall(response_bytes)
                return
            path = url.path.strip("/")
            if url.hostname and url.hostname in self.registry.vhosts:
                vhost = url.hostname
            else:
                vhost = "*"

            arguments: dict[str, Any] = {"hostname": url.hostname, "path": path}
            if url.query:
                arguments["user_input"] = url.query
            if client_tls_cert is not None:
                arguments["client_tls_certificate"] = client_tls_cert.to_cryptography()

            if len(data) >= 1025:
                self.logger.debug("Received a URI that is too long")
                response = PermanentFailureResponse(
                    code=PermanentFailureStatusCode.BAD_REQUEST
                )
            elif not raw_data.startswith(data + b"\r\n"):
                self.logger.debug("Received a request that did not end with \\r\\n")
                response = PermanentFailureResponse(
                    code=PermanentFailureStatusCode.BAD_REQUEST
                )
            elif url.username or url.password or url.fragment:
                self.logger.debug("Received a URI containing user info or fragment")
                response = PermanentFailureResponse(
                    code=PermanentFailureStatusCode.BAD_REQUEST
                )
            elif not url.scheme:
                self.logger.debug("Received a request without a URL scheme")
                response = PermanentFailureResponse(
                    code=PermanentFailureStatusCode.BAD_REQUEST
                )
            elif url.scheme != "gemini" or url.port not in {self.port, "", None}:
                self.logger.debug(
                    "Received a request for a resource this server does not serve (wrong host, port or protocol)"
                )
                response = PermanentFailureResponse(
                    code=PermanentFailureStatusCode.PROXY_REQUEST_REFUSED
                )
            elif path in self.registry.vhosts[vhost].routes:
                try:
                    response = self.registry.vhosts[vhost].routes[path](**arguments)
                except GeminiException as e:
                    response = e.response
            elif parametrized_route := self._path_in_parametrized_route(path, vhost):
                response = self.registry.vhosts[vhost].routes[parametrized_route](
                    **{
                        "regex": self.registry.vhosts[vhost].parametrized_routes[
                            parametrized_route
                        ],
                        **arguments,
                    }
                )
            elif directory_route := self._path_in_directory_route(path, vhost):
                response = self.registry.vhosts[vhost].routes[directory_route](
                    path=path.replace(directory_route.rstrip("/*"), "").lstrip("/")
                )
            else:
                response = PermanentFailureResponse(
                    code=PermanentFailureStatusCode.NOT_FOUND
                )

            response_bytes = response.assemble()
            self.logger.debug(
                get_formatted_request_log(
                    response_status=response.code,
                    size=len(response_bytes),
                    path=path,
                    query=bool(url.query),
                    certificate=client_tls_cert is not None,
                )
            )
            conn.sendall(response_bytes)
        finally:
            try:
                conn.shutdown()
                conn.close()
            except SSL.Error:
                pass

    def _path_in_directory_route(self, path: str, vhost: str) -> str | None:
        for directory_route in self.registry.vhosts[vhost].directory_routes:
            if path.startswith(directory_route.rstrip("/*")):
                return directory_route

    def _path_in_parametrized_route(self, path: str, vhost: str) -> str | None:
        for route_str, route_pat in self.registry.vhosts[
            vhost
        ].parametrized_routes.items():
            if re.match(route_pat, path):
                return route_str

    def add_vhost(self, hostname: str) -> None:
        """Add a new virtual host on this server. This needs to be called before mounting a router on a specific virtual host (except the default virtual host).

        Args:
            hostname: The hostname of the new virtual host to create.
        """
        self.registry.vhosts[hostname] = VirtualHost()
