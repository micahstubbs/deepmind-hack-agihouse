# Gemini Persistent and Media API Exercise

Run timestamp: 2026-05-31T01:11:17Z to 2026-05-31T01:11:59Z  
Harness: `scripts/exercise-gemini-surfaces.py`  
Client code exercised: `cellforge.deepmind.DeepMindClient`  
Default model: `gemini-2.5-flash`

## Summary

The repo now exercises the previously skipped Gemini surfaces through our own client code:

| Surface | Result | Evidence |
| --- | --- | --- |
| Models list | Pass | 50 models returned; image candidates included `models/gemini-2.5-flash-image`, `models/gemini-3-pro-image`, and `models/gemini-3.1-flash-image`. |
| Batch API | Pass | Created `batches/7kh08guybzkscl5phfc5aegq3t40hkrcs5q0`; final state reported done; cancel and delete cleanup calls returned `{}`. |
| File API | Pass | Uploaded `files/p3zrdldj3b8g`; fetched state `ACTIVE`, MIME `text/plain`, size `58`; delete returned `{}`. |
| Cached content | Pass | Created `cachedContents/4sj17os8zg0dk8dshpj32emy7osz96sef32rw1hq`; generated response using the cache contained the requested token; delete returned `{}`. |
| Image generation | Pass | Generated one inline PNG artifact, 904,352 bytes, SHA-256 `1d2f7ab9c36c2806e65b2946c91f98f686f8e1f12fceb1b48f50e23f9783198f`. |
| Live API WebSocket | Pass | Opened session, received `setupComplete`, received 28 server messages, streamed 90,240 bytes of PCM audio, received `turnComplete`, and closed with code 1000. |

No API keys or bearer credentials are included in this report.

## Live Notes

The native-audio Live model rejected a TEXT-only response modality during debugging with close code 1007. The successful run used `gemini-2.5-flash-native-audio-preview-12-2025` with `responseModalities: ["AUDIO"]`, matching the current Live API model behavior documented by Google.

Successful Live usage metadata:

```json
{
  "promptTokenCount": 380,
  "responseTokenCount": 50,
  "totalTokenCount": 430,
  "thoughtsTokenCount": 53,
  "responseTokensDetails": [
    {
      "modality": "AUDIO",
      "tokenCount": 50
    }
  ]
}
```

## Artifact Handling

The image generation artifact was written under ignored output:

`out/gemini-surface-exercise/20260531T011117Z/image-1.png`

The raw JSON result log was written under ignored output:

`out/gemini-surface-exercise/20260531T011117Z/results.json`

These files were not committed because they are generated run artifacts. The committed audit evidence is this sanitized markdown log plus the harness code that can reproduce the exercise with `.env` credentials.

## Verification Commands

```bash
.venv/bin/python -m pytest tests/test_deepmind.py -q
.venv/bin/python scripts/exercise-gemini-surfaces.py --batch-timeout-s 90 --live-timeout-ms 30000
```
