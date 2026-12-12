
import re


INVOICE_KEYWORDS = [
    "invoice",
    "invoice number",
    "invoice no",
    "bill to",
    "subtotal",
    "grand total",
    "amount due",
    "supplier",
    "vendor"
]


def select_invoice_context(
    text: str,
    max_chars: int = 12000
) -> str:
    """
    Select relevant sections of a document
    without passing an unlimited amount of text
    to the language model.
    """

    if len(text) <= max_chars:
        return text

    lines = text.splitlines()

    selected = []
    used = set()

    # Prioritize lines containing invoice keywords
    for index, line in enumerate(lines):

        if any(
            keyword in line.lower()
            for keyword in INVOICE_KEYWORDS
        ):

            for position in range(
                max(0, index - 3),
                min(len(lines), index + 4)
            ):

                if position not in used:
                    selected.append(
                        (position, lines[position])
                    )
                    used.add(position)

    # Preserve original ordering
    selected.sort(key=lambda item: item[0])

    result = "\n".join(
        line for _, line in selected
    )

    return result[:max_chars]


def normalize_text(text: str) -> str:
    text = text.replace("\x00", " ")

    text = re.sub(
        r"[ \t]+",
        " ",
        text
    )

    text = re.sub(
        r"\n{3,}",
        "\n\n",
        text
    )

    return text.strip()
