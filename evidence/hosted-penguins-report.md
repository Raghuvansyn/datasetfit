# DatasetFit report

Mode: **live** | Status: **completed**

Can I compare bill length and body mass across Palmer penguin species using one row per penguin, while checking missing measurements before analysis?

Inspected 200 rows across 1 of 1 candidate samples. Sample-fit results: 1 partial. Successful execution verified through 2 provider(s): exa, firecrawl. These are bounded sample observations; full-dataset coverage, column meaning, and license terms remain unverified.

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
        "type"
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
    "Requires one row per individual penguin observation.",
    "Missing measurements must be checked prior to comparative analysis."
  ]
}
```

## palmerpenguins

Fit: partial. Sample checks completed against the listed requirements. Meaning, units, complete coverage, and provenance still need review.

Source: [Recorded source](<https://github.com/allisonhorst/palmerpenguins>)
Data: [Recorded data download](<https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv>)
Published license statement (not legal clearance): CC0 1.0 Universal

### Source evidence

- [Palmer Penguins CSV Sample](<https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv>)

- Published claims [unknown]: Source-stated measurements for bill length, body mass, and species across 345 individual penguin observations, with missing values indicated by NA.
- Parseable sample [pass]: Inspected 200 rows and 8 columns.
- Required columns [pass]: All explicitly requested columns are present in the inspected sample.
- Question requirement: penguin species [pass]: Model-inferred mapping for penguin species: observed column species. 200 nonempty sample values were observed. Their semantic meaning and analytical suitability remain unverified.
- Question requirement: bill length [partial]: Model-inferred mapping for bill length: observed column bill\_length\_mm. 199 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Question requirement: body mass [partial]: Model-inferred mapping for body mass: observed column body\_mass\_g. 199 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Missing values [pass]: 0 of 1600 inspected cells are empty; this is sample-only.
- Duplicate rows [pass]: 0 identical rows in the inspected sample; primary-key uniqueness was not inferred.
- Requested time coverage [unknown]: No requested time constraint. Observed temporal grain: year. Sample time intervals span 2007-01-01 to 2009-12-31 in 200 of 200 rows using year.
- Requested geography [unknown]: No requested geographic constraint.

Limitations:
- Sample checks do not verify the complete dataset.
- Missing values (NA) are present for certain rows and must be explicitly handled during analysis.

### What can I do instead?

- **Review the question-to-column mapping** (Preserves the original question). One or more proposed requirements remain unsupported or unverified. Review the original question, proposed concepts, column meanings, and expected types against the dictionaries of permitted sources. Correct a mistaken inferred mapping explicitly while preserving required fields and source restrictions. If permitted sources cannot support the requirement, report that limitation. Changing the permitted source or dataset requires your explicit choice.
  - Recorded check: Question requirement: bill length [partial]: Model-inferred mapping for bill length: observed column bill\_length\_mm. 199 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
  - Recorded check: Question requirement: body mass [partial]: Model-inferred mapping for body mass: observed column body\_mass\_g. 199 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.

## Verified service receipts

```json
[
  {
    "route_id": "exa:post:/search",
    "provider_id": "exa",
    "http_status": 200,
    "duration_ms": 1650,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 3497,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 921,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  }
]
```

## Usage

{
  "input_tokens": 75477,
  "output_tokens": 763,
  "total_tokens": 76240,
  "model_calls": 8,
  "mcp_calls": 8,
  "sample_fetches": 1,
  "cost_usd": null,
  "token_usage_source": "provider_reported",
  "produck_credits": null,
  "token_usage_complete": true,
  "multi_service_verified": true,
  "model_backend": "api",
  "model_call_count_scope": "http_requests",
  "known_input_tokens": 75477,
  "known_output_tokens": 763,
  "known_total_tokens": 76240,
  "verified_provider_ids": [
    "exa",
    "firecrawl"
  ]
}

Unknown token or credit values are not zero. Sample-level checks cannot establish full dataset suitability.