# OpenRouter Image API

## Official Contract

Use OpenRouter image-output models through:

```text
POST https://openrouter.ai/api/v1/chat/completions
```

Send:

- `Authorization: Bearer <OPENROUTER_API_KEY>`
- `model`: an image-capable model id
- `messages`: a user prompt requesting the image
- `modalities`: `["image", "text"]` for multimodal-output models such as
  Gemini image models, or `["image"]` for image-only models
- `image_config`: supported options such as `aspect_ratio` and `image_size`

Read output from:

```text
choices[0].message.images[*].image_url.url
```

The returned URL is typically a base64-encoded PNG data URL. Decode it to an
original PNG artifact before creating optimized delivery formats.

## Model Selection

Discover current image-output models using:

```bash
curl "https://openrouter.ai/api/v1/models?output_modalities=image"
```

The bundled template defaults to `google/gemini-2.5-flash-image`, an
image-capable model listed by OpenRouter at the time this skill was created.
Verify current availability and pricing before a paid generation run. Change
`providers.yml` or pass `--model` to use another image-output model.

## Configuration Compatibility

Use common `image_config` fields only where the selected model supports them:

| Field | Typical use |
|---|---|
| `aspect_ratio` | Request compositions such as `16:9`, `4:3`, or `1:1` |
| `image_size` | Request output size such as `1K`, `2K`, or `4K` where supported |

If a request returns no `images`, verify the model output capability and
`modalities` before changing prompt content.

## Sources

- OpenRouter Image Generation documentation:
  <https://openrouter.ai/docs/guides/overview/multimodal/image-generation>
- OpenRouter Image Generation Models collection:
  <https://openrouter.ai/collections/image-models>

