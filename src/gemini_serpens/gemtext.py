from dataclasses import dataclass, field
from enum import IntEnum
from typing import Self


class HeadingLevel(IntEnum):
    """Represents the three levels of supported heading in gemtext."""

    HEADING = 1
    SUB_HEADING = 2
    SUB_SUBHEADING = 3


@dataclass
class Gemtext:
    """Allows building gemtext. Each method returns 'self' so that they can be chained. Pass it (or the return value of its render method) to a success response body."""

    _text: list[str] = field(default_factory=list)

    def add_text(self, text: str) -> Self:
        """Adds a text line to the gemtext.

        Args:
            text: The line of text to add to the gemtext.

        Returns:
            The gemtext instance.
        """
        self._text.append(text)
        return self

    def add_blank_line(self) -> Self:
        """Adds a blank text line to the gemtext. Shorthand for add_text(text=\"\")

        Returns:
            The gemtext instance.
        """
        self._text.append("")
        return self

    def add_link(self, url: str, label: str | None = None) -> Self:
        """Adds a link line to the gemtext.

        Args:
            url: The url to link. Can be absolute or relative, and supports any URL scheme.
            label: Optional label to attach to the link.

        Returns:
            The gemtext instance.
        """
        text = f"=> {url}"
        if label:
            text += f" {label}"
        self._text.append(text)
        return self

    def add_heading(self, level: HeadingLevel, text: str) -> Self:
        """Adds a heading line to the gemtext.

        Args:
            level: Which of the three supported heading level to use.
            text: The text of the heading.

        Returns:
            The gemtext instance.
        """
        self._text.append(f"{'#' * level} {text}")
        return self

    def add_list(self, items: list[str]) -> Self:
        """Adds list items to the gemtext.

        Args:
            items: List of items to add to the list.

        Returns:
            The gemtext instance.
        """
        text = ""
        for item in items:
            text += f"* {item}\r\n"
        text.rstrip("\r\n")
        self._text.append(text)
        return self

    def add_quote(self, text: str) -> Self:
        """Adds a quote line to the gemtext.

        Args:
            text: The quoted line of text to add to the gemtext.

        Returns:
            The gemtext instance.
        """
        self._text.append(f"> {text}")
        return self

    def add_pre_formatted_text(self, text: str, alt_text: str | None = None) -> Self:
        """Adds preformatted lines to the gemtext.

        Args:
            text: The text to add to the preformatted block. This can contain newlines as necessary.
            alt_text: Adds 'metadata' to the preformatted block. Can be used as a small description of the content, or to identify the programming language of a codeblock for example.

        Returns:
            The gemtext instance.
        """
        pre_formatted_text = "```"
        if alt_text:
            pre_formatted_text += alt_text
        pre_formatted_text += f"\r\n{text}\r\n```"
        self._text.append(pre_formatted_text)
        return self

    def render(self, number_of_newlines: int = 2, smart_render: bool = True) -> str:
        """Renders the gemtext to string to be used in a success response.

        Args:
            number_of_newlines: How many newlines should separate each gemtext element that was added. Defaults to two.
            smart_render: When true, will group link lines together instead of respecting the number_of_newlines argument. Defaults to True.

        Returns:
            The gemtext as a string.
        """
        text = self._text.copy()

        if smart_render is True:
            temp_text: list[str] = []
            for i, line in enumerate(self._text):
                if (
                    line.startswith("=>")
                    and i > 0
                    and self._text[i - 1].startswith("=>")
                ):
                    temp_text[-1] += "\r\n" + line
                else:
                    temp_text.append(line)
            text = temp_text.copy()

        newlines = "\r\n" * max(1, number_of_newlines)
        return newlines.join(text)
