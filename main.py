import json
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from google import genai
from google.genai import types


app = FastAPI(title="DEVFIX API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class FixRequest(BaseModel):
    error: str = Field(..., min_length=3, max_length=5000)
    language: str = Field(..., min_length=1, max_length=50)


class FixResponse(BaseModel):
    explanation: str
    fix: str


api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key) if api_key else None


@app.get("/")
async def root():
    return {"name": "DEVFIX API", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/fix", response_model=FixResponse)
async def fix_error(request: FixRequest):
    if client is None:
        raise HTTPException(
            status_code=503,
            detail="GEMINI_API_KEY environment variable is required",
        )

    prompt = f"""
You are DEVFIX, a programming error assistant.
Analyze this error using the requested programming language.

Language: {request.language}
Error: {request.error}
"""

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=FixResponse,
            ),
        )

        result = json.loads(response.text)
        return FixResponse(**result)

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Gemini API error: {exc}",
        ) from exc
