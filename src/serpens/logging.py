import logging

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
)

_logger = None


def set_log_level(level: int) -> None:
    logger = get_logger()
    logger.setLevel(level)


def get_logger() -> logging.Logger:
    global _logger

    if not _logger:
        _logger = logging.getLogger()

    return _logger


def get_formatted_request_log(
    response_status: int,
    size: int,
    path: str = "<unknown path>",
    query: bool = False,
    certificate: bool = False,
) -> str:
    return (
        f"/{path}"
        + f" [QUERY: {query}]"
        + f" [CERT: {certificate}]"
        + f" => {response_status}"
        + f" ({size} bytes)"
    )
