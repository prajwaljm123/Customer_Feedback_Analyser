"""
The backend: a small FastAPI service that analyzes ONE customer review.

Run it with:
    uv run uvicorn api:app --reload

Then the Streamlit app (app.py) will call this service for every review.
"""

from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client()

app = FastAPI()


# What the caller must SEND us
class Review(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    text: str = Field(min_length=1, max_length=5000)


# What Gemini gives back, and what we SEND to the caller.
# We keep it small on purpose -> fewer tokens used.
class Analysis(BaseModel):
    label: Literal["positive", "negative", "neutral"]
    score: int = Field(ge=1, le=5)
    theme: str = Field(pattern=r"^[a-z]+$")


@app.post("/analyze")
def analyze(review: Review) -> Analysis:
    response = client.models.generate_content(
        model="gemini-3.7-flash",
        contents=(
            "Analyze this customer review.\n"
            "label must be 'positive', 'negative', or 'neutral'.\n"
            "score must be a number from 1 (very bad) to 5 (very good).\n"
            "theme must be ONE lowercase word for the main topic "
            "(for example: delivery, taste, price, service, quality).\n"
            f"Review: {review.text}"
        ),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Analysis,
        ),
    )
    if response.parsed is None:
        raise HTTPException(
            status_code=502,
            detail="The analysis service returned no result.",
        )

    try:
        return Analysis.model_validate(response.parsed)
    except ValidationError as error:
        raise HTTPException(
            status_code=502,
            detail="The analysis service returned an invalid result.",
        ) from error
