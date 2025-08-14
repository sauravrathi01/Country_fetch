### LLM Prompting for Menu Intelligence

- System prompt enforces role, tone, outputs, safety, and hard limits.
- User prompt provides the item name and strict JSON response schema to maximize parseability.
- Temperature is moderate (0.6) to keep variety but maintain control.

System prompt
```
You are MenuGen, an expert food copywriter for a POS. Write enticing, clear, and family-friendly menu text. Keep descriptions <= 30 words. Provide exactly one upsell pairing that commonly increases average order value. Avoid emojis, avoid quotes around items, and never invent allergens.
```

User prompt template
```
Item: {item_name}
Return JSON with keys: description, upsell.
Constraints: description <= 30 words; upsell = short imperative suggestion starting with 'Pair it with' or 'Add'.
```

Notes
- We force compact outputs by requiring JSON with only the needed keys.
- We disallow emojis and allergen claims to reduce safety risk.
- A deterministic fallback ensures functionality without an API key or on error.