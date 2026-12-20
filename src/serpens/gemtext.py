from dataclasses import dataclass, field
from enum import IntEnum
from typing import Self


class HeadingLevel(IntEnum):
    HEADING = 1
    SUB_HEADING = 2
    SUB_SUBHEADING = 3


@dataclass
class Gemtext:
    _text: list[str] = field(default_factory=list)

    def add_text(self, text: str) -> Self:
        self._text.append(text)
        return self

    def add_link(self, url: str, label: str | None = None) -> Self:
        text = f"=> {url}"
        if label:
            text += f" {label}"
        self._text.append(text)
        return self

    def add_heading(self, level: HeadingLevel, text: str) -> Self:
        self._text.append(f"{'#' * level} {text}")
        return self

    def add_list(self, items: list[str]) -> Self:
        text = ""
        for item in items:
            text += f"* {item}\r\n"
        text.rstrip("\r\n")
        self._text.append(text)
        return self

    def add_quote(self, text: str) -> Self:
        self._text.append(f"> {text}")
        return self

    def add_pre_formatted_text(self, text: str, alt_text: str | None = None) -> Self:
        pre_formatted_text = "```"
        if alt_text:
            pre_formatted_text += alt_text
        pre_formatted_text += f"\r\n{text}\r\n```"
        self._text.append(pre_formatted_text)
        return self

    def render(self, number_of_newlines: int = 2) -> str:
        newlines = "\r\n" * max(1, number_of_newlines)
        return newlines.join(self._text)
