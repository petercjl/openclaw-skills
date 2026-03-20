---
name: gemini-image
description: >
  Generate, edit, and iterate on images using Gemini image models via 12API.
  Use when the user asks to create, generate, draw, design, or produce any image, illustration,
  photo, artwork, diagram, infographic, or visual content. Also use when asked to edit, modify,
  restyle, or transform an existing image. Triggers on phrases like "generate an image",
  "draw me", "create a picture", "make an illustration", "edit this image", "change the style",
  "生成图片", "画一张", "做一张图", "修改图片", "P图", "生成一个logo", "设计一张海报".
  Supports text-to-image, image editing, multi-turn iteration, Google search grounding,
  and thinking mode control. Outputs PNG files.
metadata: {"openclaw": {"requires": {"env": ["GEMINI_IMAGE_API_KEY"]}, "primaryEnv": "GEMINI_IMAGE_API_KEY"}}
---

# Gemini Image Generation

## API Configuration

- Base URL: `https://cdn.12ai.org`
- Endpoint: `POST /v1beta/models/{model}:generateContent?key={API_KEY}`
- API Key: See `references/api-config.md`

## Model Selection

| Model | When to Use |
|-------|-------------|
| `gemini-3.1-flash-image-preview` | **Default choice.** Fast, cost-effective. Supports 512px-4K, thinking level control, image search grounding. |
| `gemini-3-pro-image-preview` | Complex prompts, professional quality, multi-image compositing (up to 14 refs). Thinking always on. |

Use Flash unless the user explicitly requests high quality/pro, or the task involves complex multi-image compositing.

## Core Workflow

1. Determine the mode: text-to-image, image editing, or multi-turn iteration
2. Select model based on complexity
3. Choose aspect ratio and size based on use case (default: `16:9`, `2K`)
4. Craft the English prompt based on user's intent (translate and expand Chinese input)
5. **Present the generation plan to the user (DO NOT execute yet):**
   - The full Chinese prompt (中文提示词，给用户看的，与英文完全对应)
   - The full English prompt (英文提示词，实际发给模型的)
   - Model choice and reasoning
   - All parameters (aspect ratio, size, thinking level, etc.)
   - For image editing: what you're keeping vs. changing
   - Always show both prompts, Chinese first then English, clearly labeled
6. **Wait for user confirmation before generating.** The user may:
   - Approve as-is → proceed to step 7
   - Request prompt changes → revise and re-present (back to step 5)
   - Change parameters (model, size, ratio, etc.) → update and re-present
   - Cancel → stop, do not generate
   - **Never skip this step. Never auto-execute. The user decides when to generate.**
7. Execute via `scripts/gemini_image.py`
8. Save output PNG and present to user

### Why confirm first?

This skill is a methodology, not just a tool wrapper. The confirm-before-execute pattern:
- Lets the user learn prompt engineering by reviewing and refining prompts
- Catches mistakes early (wrong aspect ratio, missing details, wrong model)
- Enables collaboration — the user and agent co-create the prompt
- Respects the user's creative intent — they have final say before spending API credits
- Builds trust — no surprises, no wasted generations

## Execution

Always use the bundled script:

```bash
python3 {SKILL_DIR}/scripts/gemini_image.py \
  --prompt "your prompt here" \
  --model gemini-3.1-flash-image-preview \
  --aspect-ratio 16:9 \
  --size 2K \
  --output /home/admin/openclaw/workspace/output.png
```

For image editing (pass input image):

```bash
python3 {SKILL_DIR}/scripts/gemini_image.py \
  --prompt "change the sky to sunset" \
  --input /path/to/source.jpg \
  --model gemini-3-pro-image-preview \
  --aspect-ratio 16:9 \
  --size 2K \
  --output /home/admin/openclaw/workspace/edited.png
```

Additional options:

| Flag | Description |
|------|-------------|
| `--prompt` | Text prompt (required) |
| `--input` | Input image path for editing (optional, multiple allowed) |
| `--model` | Model name (default: `gemini-3.1-flash-image-preview`) |
| `--aspect-ratio` | Aspect ratio (default: `16:9`) |
| `--size` | Image size: `512px`, `1K`, `2K`, `4K` (default: `2K`) |
| `--output` | Output file path (required) |
| `--modalities` | Response modalities: `IMAGE` or `TEXT,IMAGE` (default: `IMAGE`) |
| `--thinking` | Thinking level for Flash model: `low`, `medium`, `high` (optional) |
| `--search` | Enable Google search grounding (flag, no value) |

## Prompt Tips

- Use English prompts for best results (translate user's Chinese prompts internally)
- For photorealism: include camera/lens terms ("85mm portrait lens, soft bokeh, golden hour")
- For illustrations: specify style ("kawaii-style sticker, bold outlines, cel-shading")
- For text in images: specify font style ("sans-serif font, black and white")
- Be specific about composition, lighting, mood, and subject details

### Critical: Image Reference Rules for E-commerce

When using input reference images, the prompt MUST explicitly reference each input image by its order number and enforce strict fidelity. This is non-negotiable for product images.

**Required pattern:**
- "The FIRST input image is the product. The product in the generated image MUST be exactly identical to this image — no changes to shape, color, texture, details, or proportions."
- "The SECOND input image is another product. Reproduce it exactly as shown, no modifications."
- "The THIRD input image is the reference for layout/style/sizing."

**Key insight: Do NOT over-describe products that have reference images.**
- When a reference image is provided, the model should look at the image, not your text description
- Over-describing product details (carvings, colors, textures) creates conflict between text and image, causing the model to "compromise" and deviate from the original
- Only describe what is NOT in the reference images: scene, background, lighting, atmosphere, composition, additional objects
- Keep product references short and authoritative: "EXACTLY as shown, no changes"

**Rules:**
1. Always explicitly reference input images by ordinal number (FIRST, SECOND, THIRD...)
2. For product images: short + strict ("exactly identical, no modifications") — do NOT re-describe product details
3. For style/layout reference images: explain what to reference (composition, sizing, style)
4. Input image order must match the --input flag order exactly
5. Focus prompt text on scene elements NOT present in any reference image
6. For e-commerce: product accuracy > artistic creativity

## Aspect Ratio Guide

| Use Case | Recommended |
|----------|-------------|
| Social media post | `1:1` |
| Phone wallpaper / Story | `9:16` |
| Desktop wallpaper / Presentation | `16:9` |
| Portrait / Poster | `2:3` or `3:4` |
| Landscape / Banner | `3:2` or `4:3` |
| Ultra-wide banner | `21:9` |

## Size Guide

| Size | Best For |
|------|----------|
| `512px` | Quick preview, thumbnails (Flash only) |
| `1K` | Web use, chat sharing |
| `2K` | General purpose (recommended default) |
| `4K` | Print, professional, large display |

## Detailed API Reference

For full API details, parameters, multi-turn conversation format, and resolution tables, see `references/api-config.md`.
