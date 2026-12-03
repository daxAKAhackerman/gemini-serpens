import socket
import ssl
from collections.abc import Callable
from urllib.parse import urlsplit

from serpens.response import (
    PermanentFailureResponse,
    PermanentFailureStatusCode,
    Response,
)
from serpens.route import Router


class SerpensServer:
    context: ssl.SSLContext
    registry: dict[str, Callable[..., Response]]

    def __init__(self) -> None:
        self.context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        self.context.load_cert_chain("example.crt", "example.key")
        self.context.minimum_version = ssl.TLSVersion.TLSv1_2
        self.registry = {}

    def mount(self, router: Router, path: str = "") -> None:
        path = path.strip("/")
        for route, func in router.registry.items():
            if path:
                self.registry[path + "/" + route] = func
            else:
                self.registry[route] = func

    def run(self) -> None:
        bindsocket = socket.socket()
        bindsocket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        bindsocket.bind(("127.0.0.1", 1965))
        bindsocket.listen(5)

        while True:
            newsocket, _fromaddr = bindsocket.accept()
            connstream = self.context.wrap_socket(newsocket, server_side=True)
            try:
                data = connstream.recv(1024)
                url = urlsplit(data.decode().strip())
                path = url.path.strip("/")

                arguments: dict[str, str] = {}
                if url.query:
                    arguments["user_input"] = url.query

                try:
                    response = self.registry.get(
                        path,
                        lambda: PermanentFailureResponse(
                            code=PermanentFailureStatusCode.NOT_FOUND
                        ),
                    )(**arguments)
                except TypeError:
                    response = PermanentFailureResponse(
                        code=PermanentFailureStatusCode.BAD_REQUEST,
                        error_msg="The resource was expecting something that the client did not send.",
                    )
                connstream.sendall(response.assemble())
            finally:
                connstream.shutdown(socket.SHUT_RDWR)
                connstream.close()
