# DatasetFit report

Mode: **live** | Status: **partial**

Can I compare daily PM2.5 air pollution in Delhi between January and June 2019, and identify how many valid daily observations each month provides?

One promising public city-level daily CSV was found. Its reported 2015–2020 coverage includes the requested period, but Delhi PM2.5 coverage and monthly valid observation counts remain unverified. The original Kaggle page returned no extractable content, and the CSV rows were not inspected.

Next-step advice: Suggested next steps are advice derived from recorded checks, not new findings. No new inspection or service call was made to produce them. The original brief is unchanged; any proposed change to the question requires your choice.

## Original brief

```json
{
  "question": "Can I compare daily PM2.5 air pollution in Delhi between January and June 2019, and identify how many valid daily observations each month provides?",
  "region": "Delhi",
  "start_date": "2019-01-01",
  "end_date": "2019-06-30",
  "required_columns": [],
  "time_grain": "day",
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
      "concept": "Observation date",
      "columns": [
        "date",
        "observation_date",
        "measurement_date",
        "datetime",
        "timestamp",
        "day"
      ],
      "kind": "date"
    },
    {
      "concept": "PM2.5 concentration",
      "columns": [
        "PM2.5",
        "pm2_5",
        "pm25",
        "pm2.5_concentration",
        "daily_pm25",
        "pm25_mean"
      ],
      "kind": "number"
    },
    {
      "concept": "Location",
      "columns": [
        "city",
        "location",
        "region",
        "district",
        "station",
        "site"
      ],
      "kind": "text"
    }
  ],
  "time_grain": "day",
  "date_columns": [
    "date",
    "observation_date",
    "measurement_date",
    "datetime",
    "timestamp",
    "day"
  ],
  "geography_columns": [
    "city",
    "location",
    "region",
    "district",
    "station",
    "site"
  ],
  "notes": [
    "Cover Delhi from January 1 through June 30, 2019, inclusive, using local calendar days.",
    "Verify that PM2.5 concentrations use consistent units and comparable daily aggregation methods.",
    "If multiple monitoring stations report per day, establish a consistent method for deriving a Delhi-wide daily value.",
    "Count distinct days with valid PM2.5 values in each month, excluding missing values and invalid readings according to documented quality criteria."
  ]
}
```

## Air Quality Data in India (2015–2020) — city\_day.csv

Fit: unknown. The sample download failed or timed out.

Source: [Recorded source](<https://github.com/adityarc19/aqi-india>)
Data: [Recorded data download](<https://github.com/adityarc19/aqi-india/raw/refs/heads/main/city_day.csv>)
Published license statement (not legal clearance): Unknown

### Source evidence

- [Repository description and Kaggle provenance](<https://github.com/adityarc19/aqi-india>)
- [CSV file metadata and raw download link](<https://github.com/adityarc19/aqi-india/blob/main/city_day.csv>)

- Published claims [unknown]: The repository author attributes the dataset to Rohan Rao's Kaggle collection and describes this subset as daily city-level air pollution data from an Indian air quality collection covering 2015–2020. GitHub lists a 2.45 MB CSV and provides a raw download link.

Limitations:
- Sample checks do not verify the complete dataset.
- The original Kaggle landing page could not be extracted, so licensing and upstream documentation remain unverified.
- The CSV contents were not inspected. City, Date and PM2.5 are tentative column mappings.
- Delhi coverage from January 1 through June 30, 2019, remains unverified.
- Sample could not be inspected; no rows were invented.

### What can I do instead?

- **Find an inspectable download** (Preserves the original question). A usable sample has not been established in the recorded results. Follow the recorded source page to locate a direct public CSV or flat JSON download, or request a bounded export. Confirm its format and access, then inspect it in a new audit. No replacement URL or successful download is assumed.

## Verified service receipts

```json
[
  {
    "route_id": "exa:post:/search",
    "provider_id": "exa",
    "http_status": 200,
    "duration_ms": 1272,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 3217,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 1067,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 3054,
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
  "sample_fetches": 1,
  "cost_usd": null,
  "token_usage_source": "partial_provider_reports",
  "produck_credits": null,
  "token_usage_complete": false,
  "multi_service_verified": true,
  "model_backend": "codex",
  "model_call_count_scope": "planner_invocations",
  "known_input_tokens": 92868,
  "known_output_tokens": 1259,
  "verified_provider_ids": [
    "exa",
    "firecrawl"
  ]
}

Unknown token or credit values are not zero. Sample-level checks cannot establish full dataset suitability.
