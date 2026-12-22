"""Streamlit dashboard for analyzing and saving customer reviews."""

import sqlite3
from collections import Counter
from pathlib import Path
from typing import Literal, cast
from urllib.parse import urlparse

import requests
import streamlit as st

from database import DB_FILE, HistoryRow, ReviewRecord, init_db, load_history, save_results


DEFAULT_API_URL = "http://127.0.0.1:8000"
MAX_REVIEW_LENGTH = 5000
VALID_LABELS: dict[str, Literal["positive", "negative", "neutral"]] = {
    "positive": "positive",
    "negative": "negative",
    "neutral": "neutral",
}


def load_sample_reviews() -> list[str]:
    sample_file = Path(__file__).with_name("sample_reviews.txt")
    if not sample_file.is_file():
        return []
    return [
        line.strip()
        for line in sample_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def analyze_review(review: str, api_base_url: str) -> ReviewRecord:
    base_url = api_base_url.strip().rstrip("/")
    parsed_url = urlparse(base_url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise ValueError("Enter a valid HTTP or HTTPS API base URL.")

    response = requests.post(
        f"{base_url}/analyze",
        json={"text": review},
        timeout=60,
    )
    response.raise_for_status()

    raw_payload: object = response.json()
    if not isinstance(raw_payload, dict):
        raise ValueError("The API returned an unexpected response.")
    payload = cast(dict[str, object], raw_payload)

    label = payload.get("label")
    score = payload.get("score")
    theme = payload.get("theme")
    if not isinstance(label, str) or label not in VALID_LABELS:
        raise ValueError("The API returned an unsupported sentiment label.")
    if type(score) is not int or not 1 <= score <= 5:
        raise ValueError("The API returned a score outside the expected 1–5 range.")
    if (
        not isinstance(theme, str)
        or not theme.isascii()
        or not theme.isalpha()
        or not theme.islower()
    ):
        raise ValueError("The API returned an invalid theme.")

    return {
        "review": review,
        "label": VALID_LABELS[label],
        "score": score,
        "theme": theme,
    }


try:
    init_db()
    database_ready = True
    database_error: sqlite3.Error | None = None
except sqlite3.Error as error:
    database_ready = False
    database_error = error


st.set_page_config(
    page_title="Customer Feedback Analyzer",
    page_icon="📝",
    layout="wide",
)

with st.sidebar:
    st.header("Service settings")
    api_base_url = st.text_input(
        "FastAPI base URL",
        value=DEFAULT_API_URL,
        help="The app sends each review to this service's /analyze endpoint.",
    )
    st.caption("Start the FastAPI service before analyzing reviews.")
    st.divider()
    st.caption("Local review database")
    st.code(str(DB_FILE), language=None)
    if database_ready:
        st.success("Database ready")
    else:
        st.error(f"Database unavailable: {database_error}")

st.title("Customer Feedback Analyzer")
st.caption(
    "Analyze customer sentiment, rating, and topic, then save successful results "
    "to your local review history."
)

if not database_ready:
    st.warning("Analysis is available, but results cannot be saved until the database works.")

with st.container(border=True):
    st.subheader("Analyze reviews")
    st.caption("Enter one review per line. Each review is analyzed separately.")
    with st.form("analysis_form"):
        reviews_text = st.text_area(
            "Customer reviews",
            placeholder=(
                "The food was delicious, but delivery took too long.\n"
                "Friendly staff and excellent service."
            ),
            height=180,
            max_chars=20000,
        )
        submitted = st.form_submit_button(
            "Analyze reviews",
            type="primary",
            use_container_width=True,
        )

if submitted:
    reviews = [line.strip() for line in reviews_text.splitlines() if line.strip()]
    results: list[ReviewRecord] = []
    errors: list[str] = []

    if not reviews:
        st.session_state["analysis_results"] = results
        st.session_state["analysis_errors"] = errors
        st.session_state["analysis_saved"] = False
        st.warning("Enter at least one review before submitting.")
    else:
        with st.spinner(f"Analyzing {len(reviews)} review(s)..."):
            for index, review in enumerate(reviews, start=1):
                if len(review) > MAX_REVIEW_LENGTH:
                    errors.append(
                        f"Review {index}: must be no longer than "
                        f"{MAX_REVIEW_LENGTH} characters."
                    )
                    continue
                try:
                    results.append(analyze_review(review, api_base_url))
                except requests.exceptions.Timeout:
                    errors.append(f"Review {index}: the API request timed out.")
                except requests.exceptions.ConnectionError:
                    errors.append(
                        f"Review {index}: could not connect to the API service."
                    )
                except requests.exceptions.HTTPError as error:
                    status = (
                        error.response.status_code
                        if error.response is not None
                        else "unknown"
                    )
                    errors.append(f"Review {index}: the API returned HTTP {status}.")
                except requests.exceptions.JSONDecodeError:
                    errors.append(f"Review {index}: the API returned invalid JSON.")
                except requests.exceptions.RequestException as error:
                    errors.append(f"Review {index}: API request failed: {error}")
                except ValueError as error:
                    errors.append(f"Review {index}: {error}")

        st.session_state["analysis_results"] = results
        st.session_state["analysis_errors"] = errors
        st.session_state["analysis_saved"] = False

results = cast(
    list[ReviewRecord],
    st.session_state.get("analysis_results", []),
)
errors = cast(list[str], st.session_state.get("analysis_errors", []))
results_saved = st.session_state.get("analysis_saved", False)

if errors:
    st.warning(f"{len(errors)} review(s) could not be analyzed.")
    with st.expander("Details for unsuccessful reviews"):
        for error in errors:
            st.error(error)

if results:
    st.subheader("Analysis results")
    st.write(results)

    scores = [result["score"] for result in results]
    positive_count = sum(result["label"] == "positive" for result in results)
    top_theme = Counter(result["theme"] for result in results).most_common(1)[0][0]

    review_column, score_column, sentiment_column = st.columns(3)
    review_column.metric("Analyzed", len(results))
    score_column.metric("Average score", f"{sum(scores) / len(scores):.1f} / 5")
    sentiment_column.metric(
        "Positive reviews",
        f"{positive_count / len(results):.0%}",
    )
    st.info(f"Most common topic: **{top_theme.title()}**")

    if not database_ready:
        st.warning("The database is unavailable, so these results cannot be saved.")
    elif results_saved:
        st.success(f"Saved {len(results)} review(s) to the database.")
    elif st.button("Save successful reviews", key="save_analysis_results"):
        try:
            save_results(results)
        except (sqlite3.Error, ValueError) as error:
            st.error(f"Could not save reviews: {error}")
        else:
            st.session_state["analysis_saved"] = True
            st.success(f"Saved {len(results)} review(s) to {DB_FILE}.")
elif submitted and not errors:
    st.info("No reviews were available to analyze.")

with st.expander("Saved review history"):
    if not database_ready:
        st.info("History is unavailable while the database is offline.")
    else:
        try:
            history: list[HistoryRow] = load_history()
        except sqlite3.Error as error:
            st.error(f"Could not load saved history: {error}")
        else:
            if history:
                st.caption(f"{len(history)} saved review(s), newest first")
                st.write(
                    [
                        {
                            "review": review,
                            "label": label,
                            "score": score,
                            "theme": theme,
                        }
                        for review, label, score, theme in history
                    ]
                )
            else:
                st.write("No reviews have been saved yet.")

with st.expander("Sample reviews"):
    samples = load_sample_reviews()
    if samples:
        st.write("\n".join(f"- {review}" for review in samples))
    else:
        st.caption("No sample reviews file was found.")
