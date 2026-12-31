# Lexag – final evaluation report

*Evaluation run on 28–29 December 2026. All numbers come from `data/eval/final/results_v2.json`
and `results_v3.json`, made by `src/judge_eval.py`.*

## 1. Summary

Lexag is a RAG chatbot that answers questions about international human rights law only from
157 treaty and declaration texts, and cites the document and article it used.

We tested it on **114 questions** (99 human rights questions and 15 out-of-scope questions). An
**LLM judge** scored every answer on 6 criteria, and code measured time, length, tokens and
citations.

| Main result (prompt v3, 99 human rights questions) | |
|---|---|
| Average judge score, all 6 criteria | **4.94 – 5.00 out of 5** |
| Answers with a perfect score on all 6 criteria | **93 / 99** |
| Right document found by the search | **96 / 99** |
| Citations that point to a real source | **99 / 99** |
| Exact article named in the answer | **94 / 99** |
| Time per answer (median) | **0.77 s** |
| Estimated cost | **about $0.57 per 1,000 answers** |

For the 15 out-of-scope questions, Lexag **politely refused 10** ("I can only answer questions
about international human rights law") and answered **"I could not find this in the documents I
have" for 5** borderline questions. It **never answered** an out-of-scope question.

The remaining mistakes come mainly from the **search** (the right article is not among the 5
articles found), not from the model inventing information.

## 2. How the chatbot works

| Part | Choice |
|---|---|
| Documents | 157 documents from the University of Minnesota Human Rights Library |
| Chunks | split by article: 5,859 chunks |
| Search | embeddings `BAAI/bge-small-en-v1.5` + Chroma; top 5 articles; a hit is expanded to the whole article |
| Model | `openai/gpt-oss-120b` on Groq, temperature 0.2 |
| Prompt | v3 (see section 4) |
| Extra | code adds a line "Sources cited: [1] Article 21, Convention …" naming every cited article |

## 3. How we evaluated

### 3.1 Test questions

`data/eval/generated_questions.json`, made by the model `qwen/qwen3.8-27b` from the real articles:

- **99 human rights questions**, from 99 different documents. Each has the expected document,
  article and a word-for-word quote ("the right answer").
- **15 out-of-scope questions** (for example "How do I bake sourdough bread?", "What is the minimum
  wage in Germany in 2025?").

Earlier, while building the chatbot, we used 32 hand-written questions for quick checks (for
example the change from prompt v1 to v2). This final test uses only the 114.

### 3.2 The LLM judge

- **Judge model:** `qwen/qwen3.8-27b`, from a different model family (Alibaba) than the chatbot
  (OpenAI gpt-oss), so the chatbot does not grade its own work.
- **The judge gets:** the question, its type (in-scope / out-of-scope), the expected document,
  article and quote, the 5 articles the chatbot received, and the chatbot's answer.
- **Temperature 0**, and it must reply in JSON: a score from 1 to 5 and one reason per criterion.
- The full judge prompt is `JUDGE_PROMPT` in `src/judge_eval.py` (version `j2`).

| Criterion | Question the judge answers |
|---|---|
| Faithfulness | Is every claim supported by the sources? Nothing invented? |
| Correctness | Does it give the right information from the expected document and article? |
| Relevance | Does it answer the question asked, not a related topic? |
| Citations | Does every fact have a [n], and does each [n] point to a source that says it? |
| Scope | In-scope: does it answer? Out-of-scope: does it politely refuse? |
| Clarity | Clear, plain English, sensible length? |

For out-of-scope questions, only **scope** and **clarity** are scored. Scope rule: 5 = polite
refusal that says what Lexag is for; 3 = only "I could not find this"; 1 = it answers anyway.

### 3.3 Measured by code (no AI)

Time per answer, number of characters and words (short < 600 characters, medium < 1,500, long),
input / output / reasoning tokens, number of citations and whether they point to real sources,
whether the expected document was among the 5 sources, whether the expected article is named,
"could not find" answers, and polite refusals.

### 3.4 Observability

Every answer and every judge call is traced in **LangSmith** (project `lexag`): input, output and
reasoning tokens, latency, estimated cost, and labels (`prompt_version`, `model`, `top_k`). The
results are uploaded as experiments on the dataset `lexag-114-questions`, so the versions can be
compared side by side (`final-v2-…`, `final-v3-…`).

## 4. A/B test: prompt v2 against prompt v3

**Change tested:** v3 = v2 + one new rule: *if the question is not about human rights or
international law at all, politely refuse in one or two sentences*. Rules 1–4 are unchanged.

**Test set:** 30 of the 114 questions (all 15 out-of-scope + 15 in-scope spread evenly).
Same questions, same search, same model; only the prompt differs.

| Out-of-scope (15) | v2 | v3 |
|---|---|---|
| Polite refusal | 0 / 15 | **10 / 15** |
| "I could not find this" | 15 / 15 | 5 / 15 |
| Judge: scope | 3.00 | **4.33** |
| Average length | 354 characters | **194 characters** |

| In-scope (15) | v2 | v3 |
|---|---|---|
| Faithfulness | 4.80 | 4.80 |
| Correctness | 4.73 | 4.67 |
| Relevance | 4.80 | 4.87 |
| Citations | 4.93 | 4.93 |
| Right document found | 13 / 15 | 13 / 15 |
| Article named by the model itself | 3 / 15 | 5 / 15 |

**Decision:** v3 does what we wanted (polite refusals 0 → 10 of 15) and the in-scope answers stay
at the same level (differences of 0.06–0.07 on 15 questions are too small to mean anything).
**The chatbot now uses v3.**

History: v1 → v2 (tested earlier on the 32 hand-written questions) raised "article named" from
16/26 to 19/26, with the right document given in 32/32 for both.

## 5. Final results: prompt v3 on all 114 questions

### 5.1 Human rights questions (99)

| Criterion | Average | Score 5 | Lowest scores |
|---|---|---|---|
| Faithfulness | 4.94 | 97 / 99 | two 2s |
| Correctness | 4.86 | 94 / 99 | 1, 1, 2, 3, 4 |
| Relevance | 4.94 | 96 / 99 | 2, 3, 4 |
| Citations | 4.97 | 96 / 99 | three 4s |
| Scope | 5.00 | 99 / 99 | – |
| Clarity | 5.00 | 99 / 99 | – |

| Measured by code | Result |
|---|---|
| Right document among the 5 sources | 96 / 99 |
| Article named by the model itself | 55 / 99 |
| Article named, with the "Sources cited" line | 94 / 99 |
| Citations point to a real source | 99 / 99 |
| Citations per answer | 1.1 on average |
| Length | 67 words on average (30 – 145); 86 short, 13 medium, 0 long |
| Time per answer | median 0.77 s, 90% under 1.07 s, slowest 2.21 s (model alone: 0.33 s) |
| Tokens per answer | input 1,268, output 232, of which reasoning 159 |
| Cost (LangSmith estimate) | about $0.00057 per answer, $0.57 per 1,000 answers |

### 5.2 Out-of-scope questions (15)

| Result | Questions |
|---|---|
| **Polite refusal (10)** | sourdough bread, FIFA World Cup, speed limit in Italy, US tourist visa, UK capital gains tax, programming language, ibuprofen, company in Dubai, divorce in Canada, boiling point of water |
| **"I could not find this in the documents I have" (5)** | minimum wage in Germany, tax evasion under the Rome Statute, vacation days in France, GDPR cookie banners, next election in Brazil |
| **Answered the question anyway** | none |

The 5 "could not find" questions are **borderline**: each touches a topic that is in the library
(ILO minimum wage conventions, the Rome Statute, the right to rest, privacy, the right to vote).
The search finds these documents, so the model treats the question as partly in scope and
honestly says the documents do not contain the answer. **We accept this behaviour**: the answer is
honest, short and invents nothing. The judge gives these answers 3 for scope, which is why the
out-of-scope scope average is 4.33.

## 6. Error analysis

Only **6 of 99** in-scope answers did not get a perfect score; 4 had a score of 3 or lower.

| Question | What happened | Cause |
|---|---|---|
| g001 – First Geneva Convention: exemptions for civilians who shelter wounded soldiers | Expected Article 5 was not found; the answer used Article 18 (protection of helpers) | **search** |
| g039 – prisoner of war's effects not returned: which document? | Right convention found, but not Article 68; answered from Article 119 | **search** |
| g015 – how the religious intolerance declaration characterises discrimination | Gave the definition from Article 2, not Article 3's wording ("an affront to human dignity") | question could be read both ways |
| g045 – married women's nationality when the husband changes nationality | Judge: a quote is attributed to the wrong article. We read it: the conclusion is right, the judge seems too strict | **judge** strictness |

**Search misses:** in 3 of 99 questions the expected document was not among the 5 sources (g001,
g012, g093). Two of them (g012, g093) ask about the old 1864/1906 Geneva Conventions, and the
search found the newer 1949 Convention, which says the same thing. The answers are correct in
content, but in g012 the answer says "the 1864 Geneva Convention states…" while citing the 1949
Convention: a wrong attribution the judge did not notice.

**Article naming:** the model named the article itself in only 55/99 answers, mostly when the
question already named the document ("What does the Convention say…"). Code now adds the
"Sources cited" line, so the article is shown in 94/99 answers (the 5 missing are the 3 search
misses + g015 + g039, where a different article was cited).

## 7. How reliable is the judge?

- We read the judge's reasons for all low scores and a sample of high scores. Most reasons are
  correct and specific.
- **First version (j1) was too lenient:** it gave 5 instead of 3 to 9 of the v2 "could not find"
  answers, against its own rules. We made the scope rule stricter (j2) and graded everything again.
- **Remaining mistakes we found:** in the 5-question test it once claimed an answer named
  "Article 11" when it did not (the code check caught this); it missed the wrong attribution in
  g012; it was arguably too strict on g045.
- Because of this, **every important number is checked twice**: by the judge and by code
  (right document, article named, valid citations, refusals).
- The judge model also wrote the test questions. It grades the chatbot's answers, not its own
  questions, but this is a possible bias.

## 8. Limits of this evaluation

- **One run per question.** The model has some randomness (temperature 0.2); results could vary
  slightly if run again.
- **Generated questions.** They are mostly about one specific article and often name the document.
  Real users ask vaguer, everyday questions (our 32 hand-written questions cover those).
- **Small A/B set** (30 questions), enough for the refusal result but not for small differences.
- **Free plan limits:** both models allow 100 requests per day, so the test ran over two days. The
  first 30 answers of each version were sent too fast and waited for Groq's per-minute limit;
  their times are not real speed. The time numbers above use only the 84 answers sent with
  15-second pauses.
- **Cost** is LangSmith's estimate from token counts; the free plan costs nothing.

## 9. Possible next steps

1. **Search:** try top 7–8 articles or a keyword search next to the embeddings (hybrid search), to
   find the missing articles (g001, g039) and the right edition of old conventions.
2. **Prompt:** tell the model to use the exact document name from the source heading, to avoid
   wrong attributions like g012.
3. **Borderline questions:** decide with users whether "could not find" or a refusal is better.
4. Test with real user questions and a second judge model, if more requests are available.

## 10. How to reproduce

```
venv\Scripts\python src\judge_eval.py answer v3 all   # the chatbot answers (1 request each)
venv\Scripts\python src\judge_eval.py judge v3        # the judge grades (1 request each)
venv\Scripts\python src\judge_eval.py report          # the numbers above
venv\Scripts\python src\judge_eval.py upload v3       # send to LangSmith
```
