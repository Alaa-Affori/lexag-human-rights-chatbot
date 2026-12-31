"""Text content for the Lexag page: featured quotes and example questions.

QUOTES: each one is copied word for word from data/chunks/chunks_article.json and was checked
against the named document and article (doc_id). `data_article` is the article's label in the
data; `article` is how it is shown. (The source website labels UDHR Article 1 "Article I".)

EXAMPLES: each one was run through the full chatbot and gave an answer citing the expected
document and article (checked 2026-12-25).
Each quote's "Ask about this article" question was checked the same way.
"""

QUOTES = [
    {"text": "All human beings are born free and equal in dignity and rights.",
     "doc_id": "doc_028", "title": "Universal Declaration of Human Rights",
     "article": "Article 1", "data_article": "Article I", "topic": "equality and dignity"},
    {"text": "Everyone has the right to life, liberty and security of person.",
     "doc_id": "doc_028", "title": "Universal Declaration of Human Rights",
     "article": "Article 3", "data_article": "Article 3", "topic": "the right to life, liberty and security"},
    {"text": "No one shall be held in slavery or servitude; slavery and the slave trade shall be "
             "prohibited in all their forms.",
     "doc_id": "doc_028", "title": "Universal Declaration of Human Rights",
     "article": "Article 4", "data_article": "Article 4", "topic": "slavery"},
    {"text": "No one shall be subjected to torture or to cruel, inhuman or degrading treatment "
             "or punishment.",
     "doc_id": "doc_028", "title": "Universal Declaration of Human Rights",
     "article": "Article 5", "data_article": "Article 5", "topic": "torture"},
    {"text": "No one shall be subjected to arbitrary arrest, detention or exile.",
     "doc_id": "doc_028", "title": "Universal Declaration of Human Rights",
     "article": "Article 9", "data_article": "Article 9", "topic": "arbitrary arrest and detention"},
    {"text": "Everyone has the right to seek and to enjoy in other countries asylum from "
             "persecution.",
     "doc_id": "doc_028", "title": "Universal Declaration of Human Rights",
     "article": "Article 14", "data_article": "Article 14", "topic": "asylum"},
    {"text": "Everyone has the right to education.",
     "doc_id": "doc_028", "title": "Universal Declaration of Human Rights",
     "article": "Article 26", "data_article": "Article 26", "topic": "education"},
    {"text": "Every human being has the inherent right to life.",
     "doc_id": "doc_031", "title": "International Covenant on Civil and Political Rights",
     "article": "Article 6", "data_article": "Article 6", "topic": "the right to life"},
    {"text": "Everyone shall have the right to freedom of thought, conscience and religion.",
     "doc_id": "doc_031", "title": "International Covenant on Civil and Political Rights",
     "article": "Article 18", "data_article": "Article 18", "topic": "freedom of thought, conscience and religion"},
    {"text": "States Parties recognize that every child has the inherent right to life.",
     "doc_id": "doc_053", "title": "Convention on the Rights of the Child",
     "article": "Article 6", "data_article": "Article 6", "topic": "a child's right to life"},
]

EXAMPLES = [
    "Who is considered a refugee under the 1951 Refugee Convention?",
    "Can someone under 18 be sentenced to death under the ICCPR?",
    "How does the Convention on the Rights of the Child define a child?",
    "What acts count as genocide?",
    "Does the Universal Declaration of Human Rights protect freedom of expression?",
    "What does CEDAW mean by discrimination against women?",
    "How does the Convention against Torture define torture?",
    "Does everyone have the right to education under the Universal Declaration of Human Rights?",
    "Do workers have the right to form and join trade unions under the ICESCR?",
    "Can a state restrict freedom of movement under the ICCPR?",
    "What does the Disability Convention say about accessibility?",
    "Is a treaty valid if it conflicts with a peremptory norm of international law?",
]


def quote_question(quote):
    """The question sent by "Ask about this article".

    It names the topic as well as the article: retrieval searches by meaning, so a question
    with only an article number ("What does Article 5 say?") often finds the wrong article.
    """
    return f"What does {quote['article']} of the {quote['title']} say about {quote['topic']}?"
