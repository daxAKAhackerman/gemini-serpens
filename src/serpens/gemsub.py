from dataclasses import dataclass
from datetime import UTC, datetime

from serpens.gemtext import Gemtext, HeadingLevel


@dataclass
class GemsubEntry:
    title: str
    link: str
    updated: datetime


@dataclass
class Gemsub:
    title: str
    subtitle: str | None = None
    entries: list[GemsubEntry] | None = None

    def render(self) -> str:
        gemtext = Gemtext().add_heading(level=HeadingLevel.HEADING, text=self.title)

        if self.subtitle:
            gemtext.add_heading(level=HeadingLevel.SUB_HEADING, text=self.subtitle)

        if self.entries:
            sorted_entries = sorted(self.entries, key=lambda i: i.updated, reverse=True)
            for entry in sorted_entries:
                label = f"{entry.updated.astimezone(UTC).strftime('%Y-%m-%d')} {entry.title}"
                gemtext.add_link(url=entry.link, label=label)

        return gemtext.render(number_of_newlines=1)
