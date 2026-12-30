# DatasetFit report

Mode: **live** | Status: **completed**

Can I build a daily bike-rental demand model from the UCI Bike Sharing day.csv dataset? Find a direct public CSV and corroborating dataset documentation through multiple relevant services. I need dteday, cnt, temp, hum, and windspeed. Explain documented units or scaling and target-leakage limitations; do not claim those are independently verified from a bounded sample.

Yes, UCI's documentation supports building a daily bike-rental demand model for 2011–2012 using all five requested fields. Exa identified a direct public CSV mirror, and Firecrawl retrieved the official UCI documentation. Mirror fidelity, complete date coverage, and scaling have not been independently verified. Forecasting requires leakage-safe features and chronological evaluation.

## Original brief

```json
{
  "question": "Can I build a daily bike-rental demand model from the UCI Bike Sharing day.csv dataset? Find a direct public CSV and corroborating dataset documentation through multiple relevant services. I need dteday, cnt, temp, hum, and windspeed. Explain documented units or scaling and target-leakage limitations; do not claim those are independently verified from a bounded sample.",
  "region": "",
  "start_date": "2011-01-01",
  "end_date": "2012-12-31",
  "required_columns": [
    "dteday",
    "cnt",
    "temp",
    "hum",
    "windspeed"
  ],
  "time_grain": "day",
  "mode": "live"
}
```

## UCI Bike Sharing Dataset — day.csv

Fit: partial. Sample checks completed against the listed requirements. Meaning, units, complete coverage, and provenance still need review.

Source: https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset
Data: https://raw.githubusercontent.com/danwild/bike-share-prediction/master/Bike-Sharing-Dataset/day.csv
Published license statement (not legal clearance): UCI states Creative Commons Attribution 4.0 International (CC BY 4.0), requiring appropriate attribution.

- Published claims [unknown]: UCI attributes the dataset to Hadi Fanaee-T and describes daily and hourly Capital Bikeshare rental counts with weather and seasonal information for 2011–2012. Its day.csv documentation identifies dteday as the date, cnt as total rentals including casual and registered users, temp as normalized Celsius temperature, hum as humidity divided by 100, and windspeed as wind speed divided by 67. UCI lists day.csv as a 56.2 KB file.
- Parseable sample [pass]: Inspected 200 rows and 16 columns.
- Required columns [pass]: All explicitly requested columns are present in the inspected sample.
- Question requirements [unknown]: No explicit analyzable question contract is available. Parseability alone does not prove relevance to the question.
- Missing values [pass]: 0 of 3200 inspected cells are empty; this is sample-only.
- Duplicate rows [pass]: 0 identical rows in the inspected sample; primary-key uniqueness was not inferred.
- Requested time coverage [unknown]: Requested time coverage remains unknown. Requested temporal grain: day (explicit). No valid ISO day/timestamp, YYYY-MM month, or YYYY year values were observed in recognized time columns.
- Requested geography [unknown]: No requested geographic constraint.

Limitations:
- Sample checks do not verify the complete dataset.
- The direct CSV is a third-party mirror. Its contents and equivalence to the official archive remain unverified.
- Confirm all five columns and one unique observation per date from 2011-01-01 through 2012-12-31 across the full file. A bounded sample cannot establish complete coverage or missingness.
- UCI documents temperature normalization as (t - (-8))/(39 - (-8)) but explicitly qualifies those bounds as hourly-scale only. The exact daily temperature conversion remains unresolved. The original physical wind-speed unit is unspecified.

## Verified service receipts

```json
[
  {
    "route_id": "exa:post:/search",
    "provider_id": "exa",
    "http_status": 200,
    "duration_ms": 1449,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 941,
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
  "model_calls": 7,
  "mcp_calls": 7,
  "sample_fetches": 1,
  "cost_usd": null,
  "token_usage_source": "partial_provider_reports",
  "produck_credits": null,
  "token_usage_complete": false,
  "multi_service_verified": true,
  "model_backend": "codex",
  "model_call_count_scope": "planner_invocations",
  "known_input_tokens": 71737,
  "known_output_tokens": 1261,
  "verified_provider_ids": [
    "exa",
    "firecrawl"
  ]
}

Unknown token or credit values are not zero. Sample-level checks cannot establish full dataset suitability.