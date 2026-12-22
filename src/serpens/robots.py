from dataclasses import dataclass
from enum import StrEnum


class VirtualUserAgent(StrEnum):
    """Represents the virtual user agents described in the spec."""

    ARCHIVING_CRAWLER = "archiver"
    INDEXING_CRAWLER = "indexer"
    RESEARCH_CRAWLER = "researcher"
    WEB_PROXY = "webproxy"
    ALL = "*"


@dataclass
class RobotsTxtStatement:
    """Represents a single robots.txt statement. A statement is defined by the virtual user agent it applies to. As such, it can contain multiple paths.

    Args:
        user_agent: The virtual user agent to apply the statement to.
        paths: The list of paths which the user agent should not request.
    """

    user_agent: VirtualUserAgent
    paths: list[str]


@dataclass
class RobotsTxt:
    """Allows building a robots.txt file.

    Args:
        statements: The list of robots.txt statements contiained in the file.
    """

    statements: list[RobotsTxtStatement]

    def render(self) -> str:
        """Renders the robots.txt file to string to be used in a success response.

        Returns:
            The robots.txt file as a string.
        """
        content = ""
        for statement in self.statements:
            content += f"User-Agent: {statement.user_agent}\r\n"
            for path in statement.paths:
                content += f"Disallow: {path}\r\n"
            content += "\r\n"

        return content
