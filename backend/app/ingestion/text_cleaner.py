import re


def clean_text(text: str) -> str:

    """
    Clean extracted PDF text while preserving paragraph boundaries.
    """

    if not text:
        return ""

    # Remove excessive horizontal whitespace
    text = re.sub(r"[ \t]+", " ", text)

    # Remove spaces before newline characters
    text = re.sub(r" +\n", "\n", text)

    # Replace excessive newlines with at most two
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Remove leading and trailing whitespace
    text = text.strip()

    return text