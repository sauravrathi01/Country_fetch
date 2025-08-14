## Menu Intelligence API (FastAPI)

### Setup
1. Python 3.11+
2. Create env file:
```
cp .env.example .env
# edit .env to add OPENAI_API_KEY (optional)
```
3. Install deps:
```
pip install -r requirements.txt
```

### Run
```
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### API
- POST `/generate-item-details`
  - body:
    ```json
    { "item_name": "Paneer Tikka Pizza" }
    ```
  - response:
    ```json
    {
      "item_name": "Paneer Tikka Pizza",
      "description": "…",
      "upsell": "…",
      "provider": "openai | deterministic-fallback"
    }
    ```
- GET `/healthz`

### Prompting
System prompt and user template are embedded in `app/main.py` for clarity. See comments and constraints in code. Description is capped to 30 words; upsell begins with "Pair it with" or "Add".

### Security & Limits
- Basic input validation and sanitization.
- Simple in-memory rate limiting per IP: 30 req/min.
- CORS enabled for local dev.