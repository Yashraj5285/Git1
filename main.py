import json
import os
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from google import genai
from google.genai import types


app = FastAPI(title="DEVFIX - Code Bug Finder API")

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


class CodeCheckRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=15000, description="Full source code to inspect")
    language: str = Field(..., min_length=1, max_length=50, description="Programming language (e.g., Python, C, JS)")


class CodeIssue(BaseModel):
    line_number: int
    wrong_code: str
    reason: str
    suggested_fix: str


class CodeCheckResponse(BaseModel):
    has_errors: bool
    summary: str
    issues: List[CodeIssue]
    corrected_full_code: str


api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key) if api_key else None


@app.get("/")
async def root():
    return {"name": "DEVFIX Code Bug Finder API", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/check", response_model=CodeCheckResponse)
async def check_code(request: CodeCheckRequest):
    if client is None:
        raise HTTPException(
            status_code=503,
            detail="GEMINI_API_KEY environment variable is required",
        )

    # Add line numbers to the input code so the model pinpoints exact lines
    numbered_lines = "\n".join(
        f"{idx}: {line}" for idx, line in enumerate(request.code.splitlines(), start=1)
    )

    prompt = f"""
You are a strict static code analyzer and debugging assistant.
Inspect the following {request.language} code line by line and find EVERY syntax error, logical bug, runtime crash risk, or wrong code.

Code with line numbers:
{numbered_lines}

For each mistake found, provide:
- line_number: the exact line number where the wrong code is written
- wrong_code: the exact snippet of wrong code on that line
- reason: clear explanation of why it is wrong
- suggested_fix: the corrected line of code

Also provide a brief overall summary and the complete corrected_full_code (without line number prefixes).
If there are no errors, set has_errors to false and return an empty issues list.
"""

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=CodeCheckResponse,
            ),
        )

        result = json.loads(response.text)
        return CodeCheckResponse(**result)

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Gemini API error: {exc}",
        ) from exc
