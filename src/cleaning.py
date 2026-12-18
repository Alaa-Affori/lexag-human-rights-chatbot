import re

# also matches the typo "Univesity"
SITE_NAME = r"Univ(?:er|e)sity of Minnesota Human Rights Library"

LIBRARY_NOTE = (
    r"\[The\s+Human\s+Rights\s+Library\s+wishes\s+to\s+express\s+its\s+gratitude\s+to\s+"
    r"the\s+Institute\s+Henry\s+Dunant\s+for\s+its\s+contribution\s+of\s+this\s+document\.\]"
)


def regex_step(pattern, repl="", flags=0):
    def apply(text):
        return re.sub(pattern, repl, text, flags=flags)
    return apply


STEPS = [
    # technical characters
    ("carriage_return", regex_step(r"\r", " ")),
    ("non_breaking_space", regex_step(r"\xa0", " ")),
    # HTML tags (the text inside the tags is kept)
    ("html_tags", regex_step(
        r"</?(?:i|b|em|strong|u|br|p|font|sup|sub|a)\b[^>]*>", "", re.IGNORECASE)),
    # website text that is not part of the document
    ("site_name_at_start", regex_step(r"\A\s*" + SITE_NAME)),
    ("archive_notice", regex_step(
        r"This site was archived on.*?may be limited\.", "", re.DOTALL)),
    ("library_note", regex_step(LIBRARY_NOTE)),
    ("menu", regex_step(
        r"Home\s*(?:\|\||/)?\s*Treaties\s*(?:\|\||/)?\s*Search\s*(?:\|\||/)?\s*Links")),
    # whitespace
    ("trailing_spaces", regex_step(r"[ \t]+\n", "\n")),
    ("leading_spaces", regex_step(r"^[ \t]+", "", re.MULTILINE)),
    ("multiple_spaces", regex_step(r"[ \t]+", " ")),
    ("blank_lines", regex_step(r"\n\s*\n+", "\n\n")),
]


def clean_text(text):
    """Return (cleaned_text, log). The log says how many characters each step removed."""
    log = {}
    for name, step in STEPS:
        new = step(text)
        if new != text:
            log[name] = len(text) - len(new)
        text = new
    return text.strip(), log
