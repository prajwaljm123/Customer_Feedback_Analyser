# Customer Feedback Analyzer

Analyze customer reviews with a FastAPI service and a Streamlit dashboard.
Enter one review per line to see its sentiment, 1–5 score, and main topic.
Successful analyses can be saved to a local SQLite database and viewed in the
saved-history section.

## Run locally

1. Install the locked project dependencies with `uv sync`.
2. Set `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in `.env` for `api.py`.
3. Start the API in one terminal:

   ```powershell
   uv run uvicorn api:app --reload
   ```

4. Start the UI in another terminal:

   ```powershell
   uv run streamlit run app.py
   ```

The UI expects the API at `http://127.0.0.1:8000` by default. Change its base
URL in the UI sidebar if the API runs elsewhere. Select **Save successful
reviews** to store analyzed results in `feedback.db` next to the Python files.
The database and its SQLite journal files are excluded from Git.