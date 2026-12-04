from urllib.parse import unquote_plus


class UserInput:
    data: str

    def __init__(self, data: str) -> None:
        self.data = "\r\n".join(unquote_plus(data).splitlines())
