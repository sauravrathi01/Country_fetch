import os
import time
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import httpx

# Load environment variables
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

app = FastAPI(title="Menu Intelligence API", version="1.0.0")

# CORS: allow local dev frontends
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class GenerateItemDetailsRequest(BaseModel):
    item_name: str = Field(..., min_length=2, max_length=100, description="Menu item name")


class GenerateItemDetailsResponse(BaseModel):
    item_name: str
    description: str
    upsell: str
    provider: str


# Very simple in-memory token bucket per IP
RATE_LIMIT_MAX_REQUESTS = 30
RATE_LIMIT_WINDOW_SECONDS = 60
ip_request_log: dict[str, list[float]] = {}


def is_rate_limited(ip: str) -> bool:
    now = time.time()
    window_start = now - RATE_LIMIT_WINDOW_SECONDS
    timestamps = ip_request_log.get(ip, [])
    # Remove old timestamps
    timestamps = [t for t in timestamps if t >= window_start]
    ip_request_log[ip] = timestamps
    if len(timestamps) >= RATE_LIMIT_MAX_REQUESTS:
        return True
    timestamps.append(now)
    ip_request_log[ip] = timestamps
    return False


SYSTEM_PROMPT = (
    "You are MenuGen, an expert food copywriter for a POS. Write enticing, clear,"
    " and family-friendly menu text. Keep descriptions <= 30 words. Provide exactly"
    " one upsell pairing that commonly increases average order value. Avoid emojis,"
    " avoid quotes around items, and never invent allergens."
)

USER_PROMPT_TEMPLATE = (
    "Item: {item_name}\n"
    "Return JSON with keys: description, upsell.\n"
    "Constraints: description <= 30 words; upsell = short imperative suggestion starting with 'Pair it with' or 'Add'."
)


async def call_openai(item_name: str) -> Optional[dict]:
    if not OPENAI_API_KEY:
        return None
    try:
        from openai import OpenAI  # lazy import

        client = OpenAI(api_key=OPENAI_API_KEY)
        prompt = USER_PROMPT_TEMPLATE.format(item_name=item_name)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.6,
        )
        content = response.choices[0].message.content or ""
        # naive JSON extraction if model responded with code block; fallback to simple parse
        import json, re

        match = re.search(r"\{[\s\S]*\}", content)
        if match:
            try:
                data = json.loads(match.group(0))
                return {
                    "description": data.get("description", "").strip(),
                    "upsell": data.get("upsell", "").strip(),
                }
            except Exception:
                pass
        # fallback heuristic split
        lines = [l.strip() for l in content.splitlines() if l.strip()]
        description = next((l for l in lines if l.lower().startswith("description")), "")
        upsell = next((l for l in lines if l.lower().startswith("upsell")), "")
        description = description.split(":", 1)[-1].strip()
        upsell = upsell.split(":", 1)[-1].strip()
        if description or upsell:
            return {"description": description, "upsell": upsell}
        return None
    except Exception:
        return None


def deterministic_fallback(item_name: str) -> dict:
    # Simple template-based generation as a reliable fallback
    base = item_name.strip()
    if not base:
        base = "This dish"
    description = (
        f"{base} features bold, balanced flavors, crafted fresh and served hot."
        " Perfect for sharing or savoring solo."
    )
    # Ensure <= 30 words
    words = description.split()
    if len(words) > 30:
        description = " ".join(words[:30])
    upsell = "Pair it with a chilled Mango Lassi for a refreshing finish."
    return {"description": description, "upsell": upsell}


@app.post("/generate-item-details", response_model=GenerateItemDetailsResponse)
async def generate_item_details(req: Request, body: GenerateItemDetailsRequest):
    client_ip = req.client.host if req.client else "anonymous"
    if is_rate_limited(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please try again shortly.")

    item_name = body.item_name.strip()
    if not item_name.replace(" ", "").isalnum():
        # basic sanitization: letters/numbers/spaces only
        raise HTTPException(status_code=400, detail="Invalid item name. Use letters and numbers only.")

    ai_result = await call_openai(item_name)
    if ai_result is None or not ai_result.get("description") or not ai_result.get("upsell"):
        ai_result = deterministic_fallback(item_name)
        provider = "deterministic-fallback"
    else:
        provider = "openai"

    return GenerateItemDetailsResponse(
        item_name=item_name,
        description=ai_result["description"],
        upsell=ai_result["upsell"],
        provider=provider,
    )


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}