# Gemini API Call Audit

**Date:** 2026-05-31  
**Scope:** Identify Gemini / Google DeepMind API surfaces that were not yet both called and logged in this repository, make low-risk live calls with the project `.env` credentials, and record sanitized results.

## Summary

Before this audit, the repo had code and tests for a single Gemini REST surface:

- `models.generateContent`, via `cellforge.deepmind.DeepMindClient.generate_text()`
- `cellforge --deepmind-smoke`, which verifies a simple text response

The repo did not have a markdown log of other Gemini API surfaces. I made additional low-risk calls against the current `v1beta` Gemini API using the existing `.env` API key. All live calls below returned HTTP 200. No API key, account password, request header secret, or raw embedding vector was written to this report.

## Sources Checked

- Gemini API reference: https://ai.google.dev/api
- Gemini token counting guide: https://ai.google.dev/gemini-api/docs/tokens
- Gemini embeddings guide: https://ai.google.dev/gemini-api/docs/embeddings
- Interactions API guide: https://ai.google.dev/gemini-api/docs/interactions
- Batch API guide: https://ai.google.dev/gemini-api/docs/batch-mode
- Image generation guide: https://ai.google.dev/gemini-api/docs/image-generation
- Live API guide: https://ai.google.dev/gemini-api/docs/live-guide

The official API reference lists standard generation, streaming generation, Live API, Batch API, embeddings, media generation, and utility endpoints such as files and token counting.

## Existing Call Already Covered

| Surface | Endpoint | Status before audit | Notes |
|---|---:|---|---|
| Standard text generation | `POST /v1beta/models/gemini-2.5-flash:generateContent` | Implemented and previously smoke-tested | Covered by `cellforge --deepmind-smoke` and `tests/test_deepmind.py`. |

## Live Calls Made In This Audit

| Surface | Endpoint | Result | Sanitized output |
|---|---:|---|---|
| Model list | `GET /v1beta/models` | HTTP 200 | 50 models returned. Sample names included `models/gemini-2.5-flash`, `models/gemini-2.5-pro`, `models/gemini-2.0-flash`, `models/gemini-flash-latest`, and `models/gemini-flash-lite-latest`. 37 listed models reported `generateContent`; 3 reported `embedContent`. |
| Model metadata | `GET /v1beta/models/gemini-2.5-flash` | HTTP 200 | Display name `Gemini 2.5 Flash`; input token limit `1,048,576`; output token limit `65,536`; supported methods: `generateContent`, `countTokens`, `createCachedContent`, `batchGenerateContent`. |
| Token counting | `POST /v1beta/models/gemini-2.5-flash:countTokens` | HTTP 200 | Prompt counted as `10` total tokens, all text modality. |
| Embeddings | `POST /v1beta/models/gemini-embedding-001:embedContent` | HTTP 200 | Requested `outputDimensionality: 128`; response vector dimension was `128`. First five rounded values: `0.00389`, `0.002246`, `-0.007697`, `-0.061877`, `-0.000072`. |
| Interactions API | `POST /v1beta/interactions` | HTTP 200 | `gemini-3-flash-preview` returned `status: completed`, `service_tier: standard`, and usage totals. First call used `65` total tokens. A follow-up shape check showed response text inside `steps[]` with a `model_output` entry, not the older `outputs[]` shape assumed by some docs/examples. |
| Files utility | `GET /v1beta/files` | HTTP 200 | Returned `0` files. |
| Cached content utility | `GET /v1beta/cachedContents` | HTTP 200 | Returned `0` cached contents. |
| Streaming generation | `POST /v1beta/models/gemini-2.5-flash:streamGenerateContent?alt=sse` | HTTP 200 | Returned 1 SSE data event with text `stream-ok`. |

## Calls Not Made

I did not create Batch API jobs, uploaded File API artifacts, cached-content resources, Live API WebSocket sessions, or image/media generation artifacts in this audit. Those are real Gemini surfaces, but they are not simple stateless probes:

- Batch jobs are asynchronous and can persist until cancelled/deleted.
- File uploads and cached contents create project-visible resources.
- Live API is WebSocket/session-oriented and better tested through a dedicated harness.
- Image/media generation costs more and creates binary artifacts outside this repo's current integration surface.

For this request, I limited live calls to low-cost, stateless, text/metadata endpoints plus Interactions API with `store: false`.

## Observations

1. The current `cellforge.deepmind` client only wraps `generateContent`; it does not yet expose model listing, token counting, embeddings, streaming, files, cached contents, or Interactions.
2. The API key and quota are working for both classic Gemini REST endpoints and the Interactions API.
3. The Interactions API response shape observed live uses `steps[]` with `type: thought` and `type: model_output`; code that expects only `outputs[]` will miss the text. Any future Interactions wrapper should parse `steps[].content[]` in addition to documented/example `outputs[]`.
4. `gemini-2.5-flash` reports `createCachedContent` and `batchGenerateContent` support in model metadata, so those can be added later behind explicit resource cleanup.

## Reproduction Commands

Focused integration tests:

```bash
.venv/bin/python -m pytest tests/test_deepmind.py tests/test_cli.py -q
```

Existing smoke check:

```bash
.venv/bin/python -m cellforge.cli --deepmind-smoke
```

The ad hoc audit runner used Python stdlib `urllib.request` against `https://generativelanguage.googleapis.com/v1beta` with `x-goog-api-key` loaded from `.env`. Raw sanitized call summaries were written during the session to `/tmp/gemini-api-call-audit-results.json`.

## Recommendation

Keep `cellforge.deepmind` minimal for now, but if the orchestrator work resumes, add typed methods for:

- `count_tokens()` for preflight budgeting.
- `stream_generate_text()` for interactive UI or progress updates.
- `embed_text()` only if retrieval/ranking becomes part of the demo.
- `create_interaction()` with response parsing for both `outputs[]` and `steps[].content[]`.

Do not add persistent resources such as batches, file uploads, or cached contents without paired cleanup tests.
