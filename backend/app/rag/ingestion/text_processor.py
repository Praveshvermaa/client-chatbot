
import re
import unicodedata


class TextProcessor:
    def process(self, text: str) -> str:
        if not text or not text.strip():
            raise ValueError("Input text cannot be empty.")

        # Normalize Unicode characters consistently.
        text = unicodedata.normalize("NFC", text)

        # Remove null characters.
        text = text.replace("\x00", "")

        # Normalize Windows and old Mac line endings.
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        # Clean extra spaces on each line while preserving line breaks.
        lines = []
        for line in text.split("\n"):
            line = re.sub(r"[ \t]+", " ", line)
            lines.append(line.strip())

        text = "\n".join(lines)

        # Replace 3 or more consecutive newlines with 2.
        text = re.sub(r"\n{3,}", "\n\n", text)

        return text.strip()
