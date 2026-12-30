# DatasetFit report

Mode: **live** | Status: **completed**

Can I compare sepal length and sepal width across the three Iris species using a public dataset with one row per flower?

Yes. Zenodo's public Iris CSV appears suitable for comparing sepal length and width across three species. The source describes 150 flowers, 50 per species, with measurements in centimeters. The preview shows the required columns together on individual rows. Full-file coverage and completeness remain unverified.

Next-step advice: Suggested next steps are advice derived from recorded checks, not new findings. No new inspection or service call was made to produce them. The original brief is unchanged; any proposed change to the question requires your choice.

## Original brief

```json
{
  "question": "Can I compare sepal length and sepal width across the three Iris species using a public dataset with one row per flower?",
  "region": "",
  "start_date": "",
  "end_date": "",
  "required_columns": [],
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
      "concept": "Sepal length",
      "columns": [
        "sepal_length",
        "Sepal.Length",
        "SepalLengthCm",
        "sepal length",
        "sepal_length_cm",
        "sepal length (cm)"
      ],
      "kind": "number"
    },
    {
      "concept": "Sepal width",
      "columns": [
        "sepal_width",
        "Sepal.Width",
        "SepalWidthCm",
        "sepal width",
        "sepal_width_cm",
        "sepal width (cm)"
      ],
      "kind": "number"
    },
    {
      "concept": "Iris species",
      "columns": [
        "species",
        "Species",
        "iris_species",
        "class",
        "variety",
        "target"
      ],
      "kind": "any"
    }
  ],
  "time_grain": "unspecified",
  "date_columns": [],
  "geography_columns": [],
  "notes": [
    "Each row must represent one individual flower with both sepal measurements and a species label.",
    "Verify that all three Iris species are represented and that any coded species labels have a documented mapping.",
    "Confirm measurement units and their consistency across species before comparison.",
    "The dataset must be publicly accessible."
  ]
}
```

## Edgar Anderson's Iris Data

Fit: partial. Sample checks completed against the listed requirements. Meaning, units, complete coverage, and provenance still need review.

Source: [Recorded source](<https://zenodo.org/records/1319069>)
Data: [Recorded data download](<https://zenodo.org/records/1319069/files/iris.csv?download=1>)
Published license statement (not legal clearance): CC BY 4.0, according to Zenodo metadata

### Source evidence

- [Zenodo dataset description, CSV preview, download link and license metadata](<https://zenodo.org/records/1319069>)

- Published claims [unknown]: Zenodo attributes the dataset to Edgar Anderson and reports 50 flowers each of Iris setosa, versicolor and virginica. Sepal measurements are reported in centimeters across all three species. The CSV preview shows Sepal.Length, Sepal.Width and Species together on each displayed row, consistent with one observation per flower.
- Parseable sample [pass]: Inspected 150 rows and 5 columns.
- Required columns [unknown]: No explicit column names were requested; parseability alone cannot establish relevance.
- Question requirement: Sepal length [pass]: Model-inferred mapping for Sepal length: observed column Sepal.Length. 150 of 150 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Question requirement: Sepal width [pass]: Model-inferred mapping for Sepal width: observed column Sepal.Width. 150 of 150 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Question requirement: Iris species [pass]: Model-inferred mapping for Iris species: observed column Species. 150 nonempty sample values were observed. Their semantic meaning and analytical suitability remain unverified.
- Missing values [pass]: 0 of 750 inspected cells are empty; this is sample-only.
- Duplicate rows [partial]: 1 identical rows in the inspected sample; primary-key uniqueness was not inferred.
- Requested time coverage [unknown]: No requested time constraint. No valid ISO day/timestamp, YYYY-MM month, or YYYY year values were observed in recognized time columns.
- Requested geography [unknown]: No requested geographic constraint.

Limitations:
- Sample checks do not verify the complete dataset.
- The displayed preview contains only setosa observations. All three species and their respective counts require full-file verification.
- Individual flower uniqueness, missing measurements and unit consistency have not been independently validated.
- The depositor describes this copy as primarily intended for testing the Zenodo API.

### What can I do instead?

- **Investigate missing cells and repeated rows** (Preserves the original question). The recorded sample contains missing cells or repeated rows that need interpretation. Check the source's observation unit, identifiers, missing-value definitions, and extraction process. Establish the cause before choosing a cleaning rule; do not automatically drop duplicates or impute missing values. Validate any chosen transformation separately.
  - Recorded check: Duplicate rows [partial]: 1 identical rows in the inspected sample; primary-key uniqueness was not inferred.

## Verified service receipts

```json
[
  {
    "route_id": "exa:post:/search",
    "provider_id": "exa",
    "http_status": 200,
    "duration_ms": 1005,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 3813,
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
  "known_input_tokens": 78031,
  "known_output_tokens": 1052,
  "verified_provider_ids": [
    "exa",
    "firecrawl"
  ]
}

Unknown token or credit values are not zero. Sample-level checks cannot establish full dataset suitability.
