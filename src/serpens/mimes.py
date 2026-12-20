from dataclasses import dataclass


@dataclass
class Mimetype:
    type: str
    subtype: str
    parameters: dict[str, list[str]] | None = None

    def __str__(self) -> str:
        base = f"{self.type}/{self.subtype}"

        if not self.parameters:
            return base

        parameters = []
        for parameter_key, parameter_values in self.parameters.items():
            if len(parameter_values) <= 0:
                continue
            else:
                value = ",".join(parameter_values)
                if not value.isalnum():
                    value = f'"{value}"'
            parameters.append(f"{parameter_key}={value}")

        return "; ".join([base, *parameters]).lower()


DEFAULT_MIMETYPE = Mimetype("text", "gemini")
