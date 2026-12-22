from dataclasses import dataclass
from datetime import UTC, datetime

from serpens.gemtext import Gemtext, HeadingLevel


@dataclass
class GemsubEntry:
    """Represents a single gemsub entry element.

    Args:
        title: The title of the post.
        link: Link to the post. Can be relative of absolute.
        updated: Date on which the element was updated. Will be rendered as YYYY-mm-dd.
    """

    title: str
    link: str
    updated: datetime


@dataclass
class Gemsub:
    """Allows building the contents of a gemsub page. Pass the return value of its render method to a success response body.

    Args:
        title: The title of the gemsub. Will use top level heading.
        subtitle: The subtitle of the gemsub, which is optional. Will use subheading.
        entries: List of gemsub entries. Will be sorted so the latest is at the top.
    """

    title: str
    subtitle: str | None = None
    entries: list[GemsubEntry] | None = None

    def render(self) -> str:
        """Renders the gemsub to string to be used in a success response.

        Returns:
            The gemsub as a string, separated with single CRLFs.
        """
        gemtext = Gemtext().add_heading(level=HeadingLevel.HEADING, text=self.title)

        if self.subtitle:
            gemtext.add_heading(level=HeadingLevel.SUB_HEADING, text=self.subtitle)

        if self.entries:
            sorted_entries = sorted(self.entries, key=lambda i: i.updated, reverse=True)
            for entry in sorted_entries:
                label = f"{entry.updated.astimezone(UTC).strftime('%Y-%m-%d')} {entry.title}"
                gemtext.add_link(url=entry.link, label=label)

        return gemtext.render(number_of_newlines=1)
