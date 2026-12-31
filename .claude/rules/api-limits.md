# Groq free plan limits

The project uses Groq's free plan. Limits are per model:

| Model | Used for | Limit |
|---|---|---|
| `openai/gpt-oss-120b` | the chatbot's answers | about 100 requests per day |
| `qwen/qwen3.8-27b` | writing test questions; the LLM judge | 100 requests per day (rolling 24 hours) and about 1,000 output tokens per minute |

- Before a step that calls the model, say how many requests it will use. After it, say how many
  it used.
- Test the UI without the model when possible: use Streamlit's `AppTest` with a fake
  `answer()` function.
- Scripts that call the model many times must pause between calls, save after each step, and be
  able to continue where they stopped.
- The 114-question evaluation needs more than one day's limit. Spread it over several days.
- LangSmith's free plan also has a monthly trace limit. Check the current number in LangSmith
  (Settings → Usage) before big runs such as the 114-question evaluation.
- If a limit is reached, stop and tell the user. Do not switch to another model to get around it
  without asking.
