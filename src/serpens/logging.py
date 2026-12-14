import logging

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
)

_logger = None


def get_logger(level: int):
    global _logger

    if not _logger:
        _logger = logging.getLogger()

    _logger.setLevel(level)
    return _logger


def get_formatted_request_log(
    response_status: int,
    path: str = "<unknown path>",
    query: bool = False,
    certificate: bool = False,
) -> str:
    return (
        path
        + f" [QUERY: {query}]"
        + f" [CERT: {certificate}]"
        + f" => {response_status}"
    )
