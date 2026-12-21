from dataclasses import dataclass
from enum import StrEnum


class VirtualUserAgent(StrEnum):
    ARCHIVING_CRAWLER = "archiver"
    INDEXING_CRAWLER = "indexer"
    RESEARCH_CRAWLER = "researcher"
    WEB_PROXY = "webproxy"
    ALL = "*"


@dataclass
class RobotsTxtStatement:
    user_agent: VirtualUserAgent
    paths: list[str]


@dataclass
class RobotsTxt:
    statements: list[RobotsTxtStatement]

    def render(self) -> str:
        content = ""
        for statement in self.statements:
            content += f"User-Agent: {statement.user_agent}\r\n"
            for path in statement.paths:
                content += f"Disallow: {path}\r\n"
            content += "\r\n"

        return content
