# API Configuration & Reference

## Credentials

- Base URL: `https://cdn.12ai.org` (override via `GEMINI_IMAGE_BASE_URL` env var)
- Endpoint: `POST /v1beta/models/{model}:generateContent?key={API_KEY}`
- API Key: Set via `GEMINI_IMAGE_API_KEY` environment variable
  - Supports comma-separated keys for fallback: `key1,key2`
  - First key is primary, subsequent keys are fallbacks
  - Configure in `openclaw.json` → `skills.entries.gemini-image.apiKey` or `skills.entries.gemini-image.env.GEMINI_IMAGE_API_KEY`

## Models

| Model | Features |
|-------|----------|
| `gemini-3.1-flash-image-preview` | 512px-4K, thinking level control (`low`/`medium`/`high`), image search grounding |
| `gemini-3-pro-image-preview` | 1K-4K only, thinking always on, up to 14 reference images (6 object + 5 person) |

## Request Format

### Text-to-Image

```json
{
  "contents": [{"parts": [{"text": "prompt"}]}],
  "generationConfig": {
    "responseModalities": ["IMAGE"],
    "imageConfig": {
      "aspectRatio": "16:9",
      "imageSize": "2K"
    }
  }
}
```

### Image Editing

```json
{
  "contents": [{"parts": [
    {"inline_data": {"mime_type": "image/jpeg", "data": "<BASE64>"}},
    {"text": "edit instruction"}
  ]}],
  "generationConfig": {
    "responseModalities": ["TEXT", "IMAGE"],
    "imageConfig": {"aspectRatio": "1:1", "imageSize": "2K"}
  }
}
```

### Multi-Turn Iteration

Pass conversation history in `contents` array with `role: "user"` and `role: "model"` entries. Include previous image as `inlineData` in model's response.

### Google Search Grounding

Add `"tools": [{"google_search": {}}]` to enable real-time data in image generation.

### Thinking Mode (Flash only)

```json
{
  "generationConfig": {
    "thinkingConfig": {
      "thinkingLevel": "high",
      "includeThoughts": true
    }
  }
}
```

## Response Format

```json
{
  "candidates": [{
    "content": {
      "parts": [
        {"text": "description..."},
        {"inlineData": {"mimeType": "image/png", "data": "<BASE64>"}}
      ]
    }
  }]
}
```

## Resolution Table

### Supported Aspect Ratios

`1:1`, `1:4`, `1:8`, `2:3`, `3:2`, `3:4`, `4:1`, `4:3`, `4:5`, `5:4`, `8:1`, `9:16`, `16:9`, `21:9`

### Size Options

- `512px` — Flash only
- `1K`, `2K`, `4K` — Both models

**Important:** `imageSize` must use uppercase K (`1K`/`2K`/`4K`), lowercase will be rejected.

## Limits

- No audio/video input
- Image editing only via `inline_data` (base64)
- All generated images contain SynthID watermark
- Flash: up to 14 reference images (10 object + 4 person)
- Pro: up to 14 reference images (6 object + 5 person)
