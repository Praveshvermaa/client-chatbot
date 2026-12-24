import re

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class CitationValidationResult:
    cited_sources: list[dict[str, Any]]
    valid_references: list[str]
    invalid_references: list[str]

    @property
    def is_valid(self) -> bool:
        return not self.invalid_references


class CitationValidator:

    CITATION_PATTERN = re.compile(r"\[(S[0-9]+)\]")

    def validate(
        self,
        answer: str,
        sources: list[dict[str, Any]],
    ) -> CitationValidationResult:

        if not isinstance(answer, str):
            raise TypeError("Answer must be a string.")

        if not isinstance(sources, list):
            raise TypeError("Sources must be a list.")

        source_map: dict[str, dict[str, Any]] = {}

        for source in sources:

            if not isinstance(source, dict):
                raise TypeError("Each source must be a dictionary.")

            reference = source.get("reference")

            if (
                not isinstance(reference, str)
                or not re.fullmatch(r"S[1-9][0-9]*", reference)
            ):
                raise ValueError("Missing or invalid source reference.")

            if reference in source_map:
                raise ValueError(
                    f"Duplicate source reference: {reference}"
                )

            source_map[reference] = source

        references = dict.fromkeys(
            self.CITATION_PATTERN.findall(answer)
        )

        valid_references: list[str] = []
        invalid_references: list[str] = []
        cited_sources: list[dict[str, Any]] = []

        for reference in references:

            if reference in source_map:

                valid_references.append(reference)
                cited_sources.append(source_map[reference])

            else:
                invalid_references.append(reference)

        return CitationValidationResult(
            cited_sources=cited_sources,
            valid_references=valid_references,
            invalid_references=invalid_references,
        )


citation_validator = CitationValidator()