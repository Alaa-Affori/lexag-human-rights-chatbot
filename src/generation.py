"""Answer a question with the retrieved articles and a Groq chat model (the "G" in RAG).

Steps: retrieve the top passages -> put them in a prompt -> ask the model -> return the
answer and the sources it was given.

Observability: when .env has LANGSMITH_TRACING=true, every answer is recorded in LangSmith
as one trace: "Lexag answer" -> "Search articles" + "Groq chat" (tokens, timing, model).
The Groq client and the vector store are never sent, only the question, settings and results.

Run from the project folder:
    venv\\Scripts\\python src\\generation.py
"""
import os
import re

from dotenv import load_dotenv
from groq import Groq
from langsmith import get_current_run_tree, traceable

from retrieval import retrieve

load_dotenv()  # read .env now, so the LangSmith settings are on before the first answer

MODEL = "openai/gpt-oss-120b"  # change here to try another Groq model
TOP_K = 5                      # how many passages the model gets
TEMPERATURE = 0.2              # low = more focused, less creative
PROMPT_VERSION = "v3"          # the prompt the app uses (a key of PROMPTS below); v3 won the A/B test

SYSTEM_PROMPT = """You are Lexag, an assistant that answers questions about international human rights law.

Rules:
1. Answer ONLY from the numbered sources given to you. Do not use outside knowledge.
2. Always write the article number and the document name in your sentence, taken from the source heading, for example: "Article 14 of the Universal Declaration of Human Rights says ... [2]". Readers use this to look the rule up.
3. Cite sources ONLY as a number in square brackets, like [1] or [2][3], after each fact. Do not use any other citation style.
4. Before answering, check that a source really answers the question asked, not only a related topic. If no source answers it, say: "I could not find this in the documents I have." You may then mention briefly what the sources do cover. Do not guess.
5. Be clear and short. Use plain English."""

# Every prompt version, so versions can be compared (A/B testing). Never change a version's text:
# add a new version (e.g. "v3") instead, and switch PROMPT_VERSION when it wins.
PROMPT_V1 = """You are Lexag, an assistant that answers questions about international human rights law.

Rules:
1. Answer ONLY from the numbered sources given to you. Do not use outside knowledge.
2. After each fact, cite the source number in square brackets, for example [1] or [2][3].
3. Name the document and article when you can, for example "Article 14 of the Universal Declaration of Human Rights [2]".
4. If the sources do not contain the answer, say: "I could not find this in the documents I have." Do not guess.
5. Be clear and short. Use plain English."""

# v3 = v2 + rule 5: politely refuse questions that are not about human rights (mentor's request).
PROMPT_V3 = """You are Lexag, an assistant that answers questions about international human rights law.

Rules:
1. Answer ONLY from the numbered sources given to you. Do not use outside knowledge.
2. Always write the article number and the document name in your sentence, taken from the source heading, for example: "Article 14 of the Universal Declaration of Human Rights says ... [2]". Readers use this to look the rule up.
3. Cite sources ONLY as a number in square brackets, like [1] or [2][3], after each fact. Do not use any other citation style.
4. Before answering, check that a source really answers the question asked, not only a related topic. If no source answers it, say: "I could not find this in the documents I have." You may then mention briefly what the sources do cover. Do not guess.
5. If the question is not about human rights or international law at all (for example sports, cooking, prices, travel, or national laws such as traffic rules), do not answer it and do not use the sources. Reply politely in one or two sentences: "I'm sorry, I can only answer questions about international human rights law. You could ask me, for example, about the right to education or the rights of refugees."
6. Be clear and short. Use plain English."""

PROMPTS = {"v1": PROMPT_V1, "v2": SYSTEM_PROMPT, "v3": PROMPT_V3}


def get_client():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "paste_your_key_here":
        raise SystemExit("GROQ_API_KEY is missing. Check the .env file.")
    return Groq(api_key=api_key)


def format_sources(passages):
    """Turn the passages into numbered text blocks for the prompt."""
    blocks = []
    for i, p in enumerate(passages, start=1):
        article = p["article"] or "no article number"
        blocks.append(f"[{i}] {p['title']} - {article}\n{p['text']}")
    return "\n\n".join(blocks)


def clean_answer(text):
    """Tidy the model's text: normal spaces, and citations written as [2].

    【2】 -> [2]    【1†L1-L4】 -> [1]    【1†Article 6, paragraph 5】 -> [1] (Article 6, paragraph 5)
    """
    text = text.replace("\u202f", " ").replace("\u00a0", " ")
    text = re.sub(r"【(\d+)†L\d+(?:-L\d+)?】", r"[\1]", text)  # line numbers mean nothing to users
    text = re.sub(r"【(\d+)†([^】]+)】", r"[\1] (\2)", text)
    text = re.sub(r"【(\d+)】", r"[\1]", text)
    return re.sub(r"(\[\d+\]) \(L\d+(?:-L\d+)?\)", r"\1", text)  # same, if already converted


def cited_articles_line(text, sources):
    """A line naming every cited article, added by code so it is never forgotten.

    The model often writes "The Convention requires ... [1]" without the article number.
    -> "Sources cited: [1] Article 21, Convention relating to the Status of Stateless Persons"
    """
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text)})
    parts = [f"[{s['number']}] " + (f"{s['article']}, {s['title']}" if s["article"] else s["title"])
             for s in sources if s["number"] in cited]
    return "Sources cited: " + "; ".join(parts) if parts else ""


def add_trace_metadata(**values):
    """Add labels to the current LangSmith step (does nothing when tracing is off)."""
    run = get_current_run_tree()
    if run is not None:
        run.add_metadata(values)


def _model_trace_outputs(response):
    """What LangSmith records for the model step: the reply, token counts and Groq's timing."""
    usage = response.usage
    tokens = {"input_tokens": usage.prompt_tokens, "output_tokens": usage.completion_tokens,
              "total_tokens": usage.total_tokens}
    details = usage.completion_tokens_details
    if details is not None and details.reasoning_tokens is not None:
        tokens["output_token_details"] = {"reasoning": details.reasoning_tokens}
    details = usage.prompt_tokens_details
    if details is not None and details.cached_tokens is not None:
        tokens["input_token_details"] = {"cache_read": details.cached_tokens}
    return {"choices": [{"message": {"role": "assistant",
                                     "content": response.choices[0].message.content}}],
            "usage_metadata": tokens,
            "groq_seconds": {"queue": usage.queue_time, "reading_prompt": usage.prompt_time,
                             "writing_answer": usage.completion_time, "total": usage.total_time}}


@traceable(run_type="llm", name="Groq chat", metadata={"ls_provider": "groq"},
           process_inputs=lambda i: {"messages": i.get("messages"), "model": i.get("model"),
                                     "temperature": i.get("temperature")},
           process_outputs=_model_trace_outputs)
def call_model(client, messages, model, temperature):
    """One request to the Groq model. LangSmith reads the model name for its cost table."""
    add_trace_metadata(ls_model_name=model, ls_temperature=temperature)
    return client.chat.completions.create(model=model, messages=messages, temperature=temperature)


@traceable(run_type="chain", name="Lexag answer",
           process_inputs=lambda i: {"question": i.get("question")},
           process_outputs=lambda r: {"answer": r["answer"],
                                      "sources": [f"[{s['number']}] {s['title']} - {s['article']}"
                                                  for s in r["sources"]]})
def answer(question, client=None, k=TOP_K, model=MODEL, store=None,
           prompt_version=PROMPT_VERSION, temperature=TEMPERATURE):
    """Return a dict: the question, the model's answer, and the sources it was given.

    Pass `store` when answering many questions, so the embedding model loads only once.
    k, model, prompt_version and temperature can be changed to test other versions (A/B).
    """
    add_trace_metadata(prompt_version=prompt_version, model=model, top_k=k,
                       temperature=temperature)
    client = client or get_client()
    passages = retrieve(question, k=k, store=store)
    user_message = (f"Sources:\n\n{format_sources(passages)}\n\n"
                    f"Question: {question}")
    response = call_model(client,
                          [{"role": "system", "content": PROMPTS[prompt_version]},
                           {"role": "user", "content": user_message}],
                          model, temperature)
    usage = response.usage
    details = usage.completion_tokens_details
    model_answer = clean_answer(response.choices[0].message.content)
    sources = [{"number": i, "doc_id": p["doc_id"], "title": p["title"], "article": p["article"],
                "url": p["url"], "text": p["text"]} for i, p in enumerate(passages, start=1)]
    line = cited_articles_line(model_answer, sources)
    return {"question": question,
            "answer": f"{model_answer}\n\n{line}" if line else model_answer,
            "model_answer": model_answer,  # without the line: the app lists cited sources itself
            "usage": {"input_tokens": usage.prompt_tokens, "output_tokens": usage.completion_tokens,
                      "reasoning_tokens": details.reasoning_tokens if details else None,
                      "groq_seconds": usage.total_time},
            "sources": sources}


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")  # Windows terminal: print any character
    result = answer("Who is considered a refugee under the 1951 Refugee Convention?")
    print("Question:", result["question"])
    print("\nAnswer:\n" + result["answer"])
    print("\nSources given to the model:")
    for s in result["sources"]:
        print(f"  [{s['number']}] {s['doc_id']} | {s['title']} | {s['article'] or '-'}")
