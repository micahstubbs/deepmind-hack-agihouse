# LabSpine Demo API

## GET /api/health

Returns process liveness and version metadata.

Response:

```json
{
  "ok": true,
  "service": "labspine",
  "version": "0.1.0"
}
```

## POST /api/demo

Runs one supported LabSpine diagnostic scenario.

Request:

```json
{
  "scenario": "silent_drop"
}
```

Supported scenarios:

- `silent_drop`
- `wrong_id`
- `lims_reject`
- `clean`

Response:

```json
{
  "scenario": "silent_drop",
  "summary": "Sample S003 completed the cell run but never reached LIMS.",
  "finding_class": "handoff",
  "samples": [
    {
      "sample_id": "S003",
      "cell_ok": true,
      "handoff_ok": false,
      "lims_ok": false,
      "bioinformatics_ok": false,
      "landed_as": null
    }
  ],
  "artifacts": {
    "protocol": "from opentrons import protocol_api\n...",
    "report_markdown": "# LabSpine demo report ..."
  }
}
```

Error response:

```json
{
  "error": "unsupported scenario"
}
```
