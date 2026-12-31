"""Lexag - web chat page for the human rights RAG chatbot (Streamlit).

Run from the project folder:
    venv\\Scripts\\streamlit run app\\app.py
"""
import html
import random
import re
import sys
import uuid
from pathlib import Path

import streamlit as st
from groq import APIConnectionError, APIError, RateLimitError
from langsmith import tracing_context

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))  # so we can import the project's own modules

from content import EXAMPLES, QUOTES, quote_question  # noqa: E402
from embedding import get_embeddings, get_store  # noqa: E402
from generation import answer, get_client  # noqa: E402
from retrieval import DEFAULT_METHOD  # noqa: E402

ASSETS = Path(__file__).parent / "assets"
WORDMARK_LIGHT = str(ASSETS / "lexag-wordmark-light.svg")   # navy, for the ivory page
WORDMARK_DARK = str(ASSETS / "lexag-wordmark-dark.svg")     # ivory, for the navy sidebar
FAVICON = str(ASSETS / "lexag-mark-16-light.svg")
AVATAR = str(ASSETS / "lexag-mark-32-light.svg")
EXAMPLES_SHOWN = 4

HOW_IT_WORKS = ("1. Finds the articles that match your question.\n"
                "2. Answers only from those articles.\n"
                "3. Lists every article it used.")
DISCLAIMER = ("Lexag gives general information about international human rights law. It is not "
              "legal advice and does not create a lawyer-client relationship. Answers are written "
              "by an AI model from a fixed set of documents from the University of Minnesota Human "
              "Rights Library. They can be incomplete or wrong, and the texts may not reflect later "
              "changes or how courts apply them. For advice about your own situation, consult a "
              "qualified lawyer.")

# Only what native options cannot do. Selectors use stable test ids and our own keys.
CSS = """
<style>
/* featured quote */
.lexag-hero { text-align: center; margin: 0 auto; max-width: 40rem; }
.lexag-hero blockquote {
    margin: 0; padding: 0; border: none; color: #14233C;
    font-family: SourceSerif, serif; font-weight: 600; font-size: 1.95rem; line-height: 1.3;
}
.lexag-hero figcaption { margin-top: 0.9rem; color: #5C5647; font-size: 0.9rem; }
.lexag-square {
    display: inline-block; width: 0.5rem; height: 0.5rem; background: #C5A253;
    margin-right: 0.55rem; vertical-align: 0.08em;
}
.st-key-quote_link button { color: #14233C; text-decoration: underline;
    text-decoration-color: #C5A253; text-underline-offset: 0.25em; font-size: 0.9rem; }

/* example questions: a plain list with thin dividers, sand + arrow on hover */
.st-key-examples { border-top: 1px solid #E4DAC4; gap: 0; }
.st-key-examples [data-testid="stBaseButton-tertiary"] {
    justify-content: flex-start; width: 100%; padding: 0.75rem 0.6rem;
    border-bottom: 1px solid #E4DAC4; border-radius: 0; color: #1E2430;
    transition: background-color 0.15s ease;
}
.st-key-examples [data-testid="stBaseButton-tertiary"] > div { justify-content: flex-start; width: 100%; }
.st-key-examples [data-testid="stMarkdownContainer"] p { text-align: left; padding-right: 1.5rem; }
.st-key-examples [data-testid="stBaseButton-tertiary"]::after {
    content: "\\2192"; position: absolute; right: 0.75rem; color: #14233C;
    opacity: 0; transition: opacity 0.15s ease;
}
.st-key-examples [data-testid="stBaseButton-tertiary"]:hover { background: #EFE8D8; color: #1E2430; }
.st-key-examples [data-testid="stBaseButton-tertiary"]:hover::after { opacity: 1; }
.st-key-swap [data-testid="stCaptionContainer"] { text-align: right; }
.st-key-swap button { color: #5C5647; font-size: 0.85rem; }
.st-key-swap button:hover { color: #14233C; }

/* the user's question: subtle sand background */
[class*="st-key-question-"] { background: #EFE8D8; border-radius: 8px; padding: 0.8rem 1rem; }

/* inline citation markers in the answer, e.g. [2] */
.lexag-ref { font-size: 0.72em; color: #14233C; font-weight: 600; margin-left: 1px; }

/* sources under an answer: gold square marker, thin dividers, no boxes */
[class*="st-key-sources-"] [data-testid="stExpander"] details {
    border: none; border-top: 1px solid #E4DAC4; border-radius: 0;
}
[class*="st-key-sources-"] summary p::before {
    content: ""; display: inline-block; width: 0.5rem; height: 0.5rem;
    background: #C5A253; margin-right: 0.65rem; vertical-align: 0.1em;
}
.lexag-quote {
    font-family: SourceSerif, serif; font-size: 0.98rem; line-height: 1.6;
    white-space: pre-wrap; color: #1E2430;
}

/* gold focus state on the question box */
[data-testid="stChatInput"] > div:focus-within { border-color: #C5A253; }

/* sidebar (navy): recent conversations as one-line rows, info rows pushed to the bottom */
[data-testid="stSidebarUserContent"] { display: flex; flex-direction: column; min-height: calc(100vh - 6rem); }
[data-testid="stSidebarUserContent"] > div { flex: 1; display: flex; flex-direction: column; }
[data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] { flex: 1; }
[data-testid="stLayoutWrapper"]:has(> .st-key-sidebar_info) { margin-top: auto; }
.st-key-sidebar_info { flex-grow: 0; }
.lexag-label { color: rgba(250, 247, 240, 0.6); font-size: 0.8rem; margin: 0.4rem 0 0.2rem; }
[class*="st-key-recent-"] { gap: 0; }
[class*="st-key-recent-"] button {
    width: 100%; justify-content: flex-start; padding: 0.4rem 0.6rem; border-radius: 6px;
    color: #FAF7F0; transition: background-color 0.15s ease;
}
[class*="st-key-recent-"] button > div { justify-content: flex-start; width: 100%; min-width: 0; }
[class*="st-key-recent-"] p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: left; }
[class*="st-key-recent-"] button:hover { background: rgba(250, 247, 240, 0.08); color: #FAF7F0; }
[class*="st-key-recent-active-"] button { background: rgba(250, 247, 240, 0.12); }
.st-key-new_conversation button { transition: background-color 0.15s ease; }
.st-key-new_conversation button:hover { background: rgba(250, 247, 240, 0.08); color: #FAF7F0; }
[data-testid="stSidebar"] [data-testid="stExpander"] details { border: none; background: transparent; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary {
    padding-left: 0; padding-right: 0; background: transparent; transition: opacity 0.15s ease;
}
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover { opacity: 0.75; }
[data-testid="stSidebar"] [data-testid="stExpanderDetails"] { border-top: none; padding-left: 1.4rem; }
[data-testid="stSidebar"] button:focus-visible,
[data-testid="stSidebar"] summary:focus-visible { outline: 2px solid #C5A253; outline-offset: 2px; }
</style>
"""


@st.cache_resource(show_spinner="Loading the legal library (first time only)...")
def load_backend():
    """Load the embedding model, the vector store and the Groq client once per server."""
    return get_client(), get_store(DEFAULT_METHOD, get_embeddings())


def ask(question, conversation_id, turn):
    """Answer one question; on errors return a friendly message instead of crashing.

    In LangSmith the trace is tagged "app", and `thread_id` groups the questions of one
    conversation together (Threads view). `turn` is 1 for the first question, 2 for the next...
    """
    client, store = load_backend()
    try:
        with tracing_context(tags=["app"],
                             metadata={"source": "app", "thread_id": conversation_id, "turn": turn}):
            result = answer(question, client=client, store=store)
        # model_answer: without the "Sources cited" line, because show_sources lists them below
        return result["model_answer"], result["sources"]
    except RateLimitError:
        return ("Lexag has reached today's free usage limit for the language model. "
                "Please try again later."), []
    except APIConnectionError:
        return "Lexag could not reach the language model. Please check the internet connection.", []
    except APIError as e:
        return f"The language model returned an error ({e.__class__.__name__}). Please try again.", []


def answer_html(text):
    """Answer text with [n] markers shown as small raised references."""
    text = html.escape(text, quote=False).replace("$", r"\$")   # '$' is not a math formula
    return re.sub(r"\[(\d+)\]", r'<sup class="lexag-ref">[\1]</sup>', text)


def show_sources(sources, reply, key):
    """The cited documents and articles; each one opens to the article text."""
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", reply)}
    shown = [s for s in sources if s["number"] in cited]
    if not shown:
        return
    with st.container(key=key, gap=None):
        st.caption("Sources")
        for s in shown:
            with st.expander(f"{s['title']} · {s['article'] or 'General text'}"):
                if s.get("text"):   # st.html: shown as written, no Markdown lists or headings
                    st.html(f'<div class="lexag-quote">{html.escape(s["text"].strip())}</div>')
                if s.get("url"):
                    st.markdown(f"[Read the full document]({s['url']})")


# ---------------------------------------------------------------- session state
state = st.session_state
if "conversations" not in state:
    state.conversations = []        # [{"title": first question, "messages": [...]}], this session only
    state.current = None            # index of the open conversation; None = start page
    state.quote = random.choice(QUOTES)
    state.example_order = random.sample(EXAMPLES, len(EXAMPLES))
    state.example_page = 0


def ask_question(question):
    """Add a question to the open conversation, or start a new one with it."""
    question = question.strip()
    if not question:
        return
    if state.current is None:
        state.conversations.append({"id": str(uuid.uuid4()), "title": question, "messages": []})
        state.current = len(state.conversations) - 1
    state.conversations[state.current]["messages"].append({"role": "user", "content": question})


def submit_typed():
    ask_question(state.get("question") or "")


def new_conversation():
    state.current = None


def open_conversation(index):
    state.current = index


def show_other_questions():
    state.example_page = (state.example_page + 1) % (len(EXAMPLES) // EXAMPLES_SHOWN)


# ---------------------------------------------------------------- page
st.set_page_config(page_title="Lexag · Human rights law, with sources", page_icon=FAVICON,
                   layout="centered", initial_sidebar_state="collapsed")
st.logo(WORDMARK_DARK, icon_image=WORDMARK_LIGHT, size="large")
st.markdown(CSS, unsafe_allow_html=True)
messages = state.conversations[state.current]["messages"] if state.current is not None else []

with st.sidebar:
    if state.current is not None:
        st.button("New conversation", key="new_conversation", icon=":material/add:",
                  on_click=new_conversation, width="stretch")
    if state.conversations:
        st.markdown('<p class="lexag-label">Recent</p>', unsafe_allow_html=True)
        for i in reversed(range(len(state.conversations))):
            active = "active-" if i == state.current else ""
            with st.container(key=f"recent-{active}{i}"):
                st.button(state.conversations[i]["title"], key=f"open_{i}", type="tertiary",
                          on_click=open_conversation, args=(i,), width="stretch")
    with st.container(key="sidebar_info"):
        with st.expander("How it works"):
            st.markdown(HOW_IT_WORKS)
        with st.expander("Disclaimer"):
            st.caption(DISCLAIMER)

if not messages:
    # ---- start page: featured article, question box, example questions
    quote = state.quote
    st.html(f'<figure class="lexag-hero"><blockquote>&ldquo;{html.escape(quote["text"])}&rdquo;'
            f'</blockquote><figcaption><span class="lexag-square"></span>'
            f'{html.escape(quote["title"])} &middot; {html.escape(quote["article"])}</figcaption></figure>')
    with st.container(key="quote_link", horizontal_alignment="center"):
        st.button("Ask about this article", key="ask_quote", type="tertiary",
                  on_click=ask_question, args=(quote_question(quote),))
    with st.container(key="ask"):
        st.chat_input("Ask about a right, a treaty or an article", key="question",
                      on_submit=submit_typed)
    start = state.example_page * EXAMPLES_SHOWN
    with st.container(key="examples"):
        for i, example in enumerate(state.example_order[start:start + EXAMPLES_SHOWN]):
            st.button(example, key=f"example_{i}", type="tertiary", width="stretch",
                      on_click=ask_question, args=(example,))
    with st.container(key="swap", horizontal=True, horizontal_alignment="distribute",
                      vertical_alignment="center"):
        st.button("Show other questions", key="swap_questions", type="tertiary", icon=":material/refresh:",
                  on_click=show_other_questions)
        st.caption("Legal information, not legal advice.")
else:
    # ---- conversation
    # A question still waiting for its answer: a user message not followed by an answer.
    # If a new question is sent while one is being answered, Streamlit stops the first run;
    # the first question is then still waiting here and is answered first, in order.
    waiting = next((i for i, m in enumerate(messages) if m["role"] == "user"
                    and (i + 1 == len(messages) or messages[i + 1]["role"] == "user")), None)
    for i, msg in enumerate(messages):
        if msg["role"] == "user":
            with st.container(key=f"question-{state.current}-{i}"):
                st.markdown(html.escape(msg["content"], quote=False))
        else:
            with st.chat_message("assistant", avatar=AVATAR):
                st.markdown(answer_html(msg["content"]), unsafe_allow_html=True)
                show_sources(msg.get("sources", []), msg["content"],
                             key=f"sources-{state.current}-{i}")
        if i == waiting:
            with st.chat_message("assistant", avatar=AVATAR):
                with st.spinner("Searching the documents..."):
                    conversation = state.conversations[state.current]
                    turn = sum(m["role"] == "user" for m in messages[:i + 1])
                    reply, sources = ask(msg["content"], conversation["id"], turn)
            messages.insert(i + 1, {"role": "assistant", "content": reply, "sources": sources})
            st.rerun()   # redraw with the answer in place (and answer the next waiting question)

    st.chat_input("Ask a follow-up question", key="question", on_submit=submit_typed)
