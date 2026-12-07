import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException, status


load_dotenv(Path(__file__).resolve().parents[3] / ".env")


async def generate_story(topic: str, age_band: str, language: str) -> dict[str, str]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI story generation is not configured. Set GEMINI_API_KEY on the backend.",
        )

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    language_name = "Kannada" if language == "kn" else "English"
    prompt = (
        "Create an original, age-appropriate children's story. "
        "Do not include violence, frightening content, romantic content, profanity, "
        "personal data requests, or unsafe instructions. "
        f"The intended age group is {age_band}. Write in simple {language_name}, "
        "with a warm, positive ending and approximately 120 to 220 words. "
        f"Story idea: {topic}\n"
        'Return only valid JSON with exactly two string fields: "title" and "content".'
    )

    try:
        async with httpx.AsyncClient(timeout=35) as client:
            response = await client.post(
                url,
                headers={"x-goog-api-key": api_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "temperature": 0.7,
                        "maxOutputTokens": 900,
                    },
                    "safetySettings": [
                        {"category": category, "threshold": "BLOCK_MEDIUM_AND_ABOVE"}
                        for category in (
                            "HARM_CATEGORY_HARASSMENT",
                            "HARM_CATEGORY_HATE_SPEECH",
                            "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                            "HARM_CATEGORY_DANGEROUS_CONTENT",
                        )
                    ],
                },
            )
        response.raise_for_status()
        parts = response.json()["candidates"][0]["content"]["parts"]
        generated_text = "".join(part["text"] for part in parts if "text" in part)
        result = json.loads(generated_text)
        title = result.get("title")
        content = result.get("content")
        if not isinstance(title, str) or not isinstance(content, str):
            raise ValueError("AI response is missing story text.")
        title = title.strip()
        content = content.strip()
        if not 2 <= len(title) <= 100 or not 20 <= len(content) <= 5000:
            raise ValueError("AI response is outside supported story limits.")
        return {"title": title, "content": content}
    except httpx.HTTPStatusError as error:
        if error.response.status_code in {400, 401, 403, 404}:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The AI story service rejected its configuration or request.",
            ) from error
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI story service is temporarily unavailable. Please try again.",
        ) from error
    except (httpx.HTTPError, IndexError, KeyError, TypeError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The AI story service returned an invalid response. Please try again.",
        ) from error
