# DatasetFit report

Mode: **live** | Status: **failed**

Can I compare bill length and body mass across Palmer penguin species using one row per penguin, while checking missing measurements before analysis?



## Run error

The configured model is currently unavailable.

Next-step advice: Suggested next steps are advice derived from recorded checks, not new findings. No new inspection or service call was made to produce them. The original brief is unchanged; any proposed change to the question requires your choice.

## Original brief

```json
{
  "question": "Can I compare bill length and body mass across Palmer penguin species using one row per penguin, while checking missing measurements before analysis?",
  "region": "",
  "start_date": "",
  "end_date": "",
  "required_columns": [
    "species",
    "bill_length_mm",
    "body_mass_g"
  ],
  "time_grain": "unspecified",
  "mode": "live"
}
```

## Question interpreted before discovery

AI-inferred requirements are hypotheses, not verified semantics. Review mappings and assumptions. Explicit user fields remain separate.

```json
{
  "source": "model_inferred",
  "fields": [
    {
      "concept": "penguin species",
      "columns": [
        "species",
        "penguin_species",
        "name"
      ],
      "kind": "text"
    },
    {
      "concept": "bill length",
      "columns": [
        "bill_length_mm",
        "bill_length",
        "culmen_length_mm"
      ],
      "kind": "number"
    },
    {
      "concept": "body mass",
      "columns": [
        "body_mass_g",
        "body_mass",
        "mass_g"
      ],
      "kind": "number"
    }
  ],
  "time_grain": "unspecified",
  "date_columns": [],
  "geography_columns": [],
  "notes": [
    "Assumes one row per individual penguin as requested.",
    "Requires filtering or imputation for missing bill length and body mass measurements."
  ]
}
```

## Verified service receipts

```json
[
  {
    "route_id": "exa:post:/search",
    "provider_id": "exa",
    "http_status": 200,
    "duration_ms": 966,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 1034,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  }
]
```

## Usage

{
  "input_tokens": null,
  "output_tokens": null,
  "total_tokens": null,
  "model_calls": 8,
  "mcp_calls": 8,
  "sample_fetches": 0,
  "cost_usd": null,
  "token_usage_source": "partial_provider_reports",
  "produck_credits": null,
  "token_usage_complete": false,
  "multi_service_verified": true,
  "model_backend": "api",
  "model_call_count_scope": "http_requests",
  "known_input_tokens": 26430,
  "known_output_tokens": 504,
  "known_total_tokens": 26934,
  "verified_provider_ids": [
    "exa",
    "firecrawl"
  ]
}

Unknown token or credit values are not zero. Sample-level checks cannot establish full dataset suitability.