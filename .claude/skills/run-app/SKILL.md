---
name: run-app
description: Start the Lexag Streamlit web app and open it in the browser, or just open it if it is already running. Use when the user asks to run, start, open or show the app. Uses no Groq requests.
---

# Run the app

1. Check if the app is already running:
   ```
   curl -s -o /dev/null -w "%{http_code}" http://localhost:8501
   ```
   `200` means it is running: skip to step 3.
2. If not, start it **in the background** from the project folder:
   ```
   venv\Scripts\streamlit run app\app.py --server.port 8501 --server.headless true
   ```
   Wait until `http://localhost:8501` answers `200` (check every 2 seconds, at most 1 minute).
   If it does not start, read the server output and explain the error simply.
3. Open the page in the user's browser:
   ```
   start "" "http://localhost:8501"
   ```
4. Tell the user:
   - the address: http://localhost:8501,
   - press F5 if an old tab is open,
   - the first question takes a few seconds longer (the search model loads),
   - every question uses 1 Groq request and is traced in LangSmith with the tag `app`.
5. Do not stop the server unless the user asks.
