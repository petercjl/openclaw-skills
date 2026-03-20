#!/usr/bin/env python3
"""Gemini image generation via 12API."""

import argparse
import base64
import json
import mimetypes
import os
import sys
import urllib.request
import urllib.error

# API keys from environment variables (comma-separated for fallback support)
# Primary: GEMINI_IMAGE_API_KEY (single key or comma-separated: "key1,key2")
# Base URL: GEMINI_IMAGE_BASE_URL (default: https://cdn.12ai.org)
BASE_URL = os.environ.get("GEMINI_IMAGE_BASE_URL", "https://cdn.12ai.org")

def _load_api_keys():
    raw = os.environ.get("GEMINI_IMAGE_API_KEY", "")
    if not raw:
        print("Error: GEMINI_IMAGE_API_KEY environment variable not set.", file=sys.stderr)
        print("Set it in openclaw.json under skills.entries.gemini-image.env", file=sys.stderr)
        sys.exit(1)
    keys = [k.strip() for k in raw.split(",") if k.strip()]
    if not keys:
        print("Error: GEMINI_IMAGE_API_KEY is empty.", file=sys.stderr)
        sys.exit(1)
    return keys


def build_payload(args):
    parts = []

    # Add input images for editing
    if args.input:
        for img_path in args.input:
            mime = mimetypes.guess_type(img_path)[0] or "image/jpeg"
            with open(img_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()
            parts.append({"inline_data": {"mime_type": mime, "data": img_b64}})

    parts.append({"text": args.prompt})

    modalities = args.modalities.split(",")

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseModalities": modalities,
            "imageConfig": {
                "aspectRatio": args.aspect_ratio,
                "imageSize": args.size,
            },
        },
    }

    # Google search grounding
    if args.search:
        payload["tools"] = [{"google_search": {}}]

    # Thinking config (Flash model only)
    if args.thinking:
        payload["generationConfig"]["thinkingConfig"] = {
            "thinkingLevel": args.thinking,
            "includeThoughts": True,
        }

    return payload


def main():
    parser = argparse.ArgumentParser(description="Generate images with Gemini")
    parser.add_argument("--prompt", required=True, help="Text prompt")
    parser.add_argument("--input", action="append", help="Input image path (for editing, repeatable)")
    parser.add_argument("--model", default="gemini-3.1-flash-image-preview", help="Model name")
    parser.add_argument("--aspect-ratio", default="16:9", help="Aspect ratio")
    parser.add_argument("--size", default="2K", help="Image size: 512px, 1K, 2K, 4K")
    parser.add_argument("--output", required=True, help="Output file path")
    parser.add_argument("--modalities", default="IMAGE", help="Response modalities: IMAGE or TEXT,IMAGE")
    parser.add_argument("--thinking", choices=["low", "medium", "high"], help="Thinking level (Flash only)")
    parser.add_argument("--search", action="store_true", help="Enable Google search grounding")
    args = parser.parse_args()

    payload = build_payload(args)
    data = json.dumps(payload).encode()

    import time as _time
    max_retries = 3
    result = None
    api_keys = _load_api_keys()

    for key_idx, api_key in enumerate(api_keys):
        key_label = f"key-{key_idx + 1}" if len(api_keys) > 1 else "primary"
        url = f"{BASE_URL}/v1beta/models/{args.model}:generateContent?key={api_key}"
        success = False

        for attempt in range(1, max_retries + 1):
            try:
                _req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(_req, timeout=300) as resp:
                    result = json.loads(resp.read().decode())
                success = True
                if key_idx > 0:
                    print(f"[Info] Used fallback key ({key_label} group)", file=sys.stderr)
                break
            except urllib.error.HTTPError as e:
                body = e.read().decode() if e.fp else ""
                print(f"[{key_label}] API error {e.code}: {body}", file=sys.stderr)
                # Don't retry on 4xx client errors for same key, try next key instead
                if 400 <= e.code < 500:
                    break
                # For 5xx, retry with same key
                if attempt < max_retries:
                    _time.sleep(5 * attempt)
                    continue
                break
            except (TimeoutError, ConnectionError, OSError) as e:
                print(f"[{key_label}] Attempt {attempt}/{max_retries} failed: {e}", file=sys.stderr)
                if attempt < max_retries:
                    _time.sleep(5 * attempt)
                else:
                    break

        if success:
            break
    else:
        print("All API keys exhausted.", file=sys.stderr)
        sys.exit(1)

    # Extract image and text from response
    candidates = result.get("candidates", [])
    if not candidates:
        print("No candidates in response", file=sys.stderr)
        print(json.dumps(result, indent=2, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)

    parts = candidates[0].get("content", {}).get("parts", [])
    image_saved = False
    for part in parts:
        if "inlineData" in part:
            img_bytes = base64.b64decode(part["inlineData"]["data"])
            with open(args.output, "wb") as f:
                f.write(img_bytes)
            print(f"Image saved: {args.output} ({len(img_bytes) / 1024:.0f} KB)")
            image_saved = True
        elif "text" in part:
            print(part["text"])

    if not image_saved:
        print("No image in response", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
