"""Query analysis for the RAG pipeline (Member 4)."""


def analyze_query(ticket: dict) -> str:
    """Build the search text for a ticket.

    The text is the sanitized description plus the category name written as
    plain words (card_fraud -> "card fraud"). The input dictionary is not changed.
    Raises ValueError if the ticket has no usable description.
    """
    if not isinstance(ticket, dict):
        raise ValueError("ticket must be a dictionary")

    description = ticket.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("ticket description is required")

    parts = [description.strip()]

    category = ticket.get("category")
    if isinstance(category, str) and category and category != "other":
        parts.append(category.replace("_", " "))

    return " ".join(parts)
