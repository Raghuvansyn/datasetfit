# DatasetFit report

Mode: **live** | Status: **completed**

Using only the standard Gapminder country panel, can I compare daily GDP per capita, population, and life expectancy across countries from 2002-01-01 through 2007-12-31? Use the canonical country/year/pop/gdpPercap/lifeExp data, not a newer annual indicator series or a substituted dataset. Assess whether the original observations support the requested daily analysis without interpolation.

Inspected 200 rows across 1 of 1 candidate samples. Sample-fit results: 1 partial. Successful execution verified through 2 provider(s): exa, firecrawl. These are bounded sample observations; full-dataset coverage, column meaning, and license terms remain unverified.

Next-step advice: Suggested next steps are advice derived from recorded checks, not new findings. No new inspection or service call was made to produce them. The original brief is unchanged; any proposed change to the question requires your choice.

## Original brief

```json
{
  "question": "Using only the standard Gapminder country panel, can I compare daily GDP per capita, population, and life expectancy across countries from 2002-01-01 through 2007-12-31? Use the canonical country/year/pop/gdpPercap/lifeExp data, not a newer annual indicator series or a substituted dataset. Assess whether the original observations support the requested daily analysis without interpolation.",
  "region": "",
  "start_date": "2002-01-01",
  "end_date": "2007-12-31",
  "required_columns": [
    "country",
    "year",
    "pop",
    "gdpPercap",
    "lifeExp"
  ],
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
      "concept": "country",
      "columns": [
        "country",
        "nation",
        "name"
      ],
      "kind": "text"
    },
    {
      "concept": "year",
      "columns": [
        "year",
        "time_year"
      ],
      "kind": "number"
    },
    {
      "concept": "population",
      "columns": [
        "pop",
        "population"
      ],
      "kind": "number"
    },
    {
      "concept": "gdp per capita",
      "columns": [
        "gdpPercap",
        "gdp_per_capita"
      ],
      "kind": "number"
    },
    {
      "concept": "life expectancy",
      "columns": [
        "lifeExp",
        "life_expectancy"
      ],
      "kind": "number"
    }
  ],
  "time_grain": "day",
  "date_columns": [],
  "geography_columns": [
    "country"
  ],
  "notes": [
    "Standard Gapminder panel provides annual data, not daily observations.",
    "Daily analysis of Gapminder data requires temporal interpolation or constant assumption per year."
  ]
}
```

## Gapminder Data Repository

Fit: partial. Sample checks completed against the listed requirements. Meaning, units, complete coverage, and provenance still need review.

Source: [Recorded source](<https://www.gapminder.org/data/>)
Data: [Recorded data download](<https://raw.githubusercontent.com/jstaf/gapminder/master/gapminder/gapminder.csv>)
Published license statement (not legal clearance): Open License / Free material

### Source evidence

- [Gapminder Data Landing Page](<https://www.gapminder.org/data/>)

- Published claims [unknown]: Source states data contains canonical country/year/pop/gdpPercap/lifeExp indicators structured annually or at multi-year intervals, without native daily granularity.
- Parseable sample [pass]: Inspected 200 rows and 6 columns.
- Required columns [pass]: All explicitly requested columns are present in the inspected sample.
- Question requirement: country [pass]: Model-inferred mapping for country: observed column country. 200 nonempty sample values were observed. Their semantic meaning and analytical suitability remain unverified.
- Question requirement: year [pass]: Model-inferred mapping for year: observed column year. 200 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Question requirement: population [pass]: Model-inferred mapping for population: observed column pop. 200 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Question requirement: gdp per capita [pass]: Model-inferred mapping for gdp per capita: observed column gdpPercap. 200 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Question requirement: life expectancy [pass]: Model-inferred mapping for life expectancy: observed column lifeExp. 200 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Missing values [pass]: 0 of 1200 inspected cells are empty; this is sample-only.
- Duplicate rows [pass]: 0 identical rows in the inspected sample; primary-key uniqueness was not inferred.
- Requested time coverage [partial]: 32 of 200 rows with unambiguous time values have interval overlap with 2002-01-01 to 2007-12-31. Some observations are coarser than the requested grain; finer coverage has not been established. Requested temporal grain: day (explicit). Observed temporal grain: year. Sample time intervals span 1952-01-01 to 2007-12-31 in 200 of 200 rows using year. These observations do not establish full dataset coverage.
- Requested geography [unknown]: No requested geographic constraint.

Limitations:
- Sample checks do not verify the complete dataset.
- Data is recorded at annual or 5-year intervals; daily analysis requires temporal interpolation or constant-value assumptions.
- Exact daily fluctuations within a calendar year are unobserved in the canonical dataset.

### What can I do instead?

- **Keep the daily question** (Preserves the original question). The recorded time check has not established the finer resolution the question needs. Preserve the original question and source restrictions. Check whether permitted sources provide observations at the requested resolution; if they do not, report that limitation. Changing the permitted source or dataset requires your explicit choice. Verify timestamp definitions and actual sampling frequency; interpolation would not create newly observed measurements.
  - Recorded check: Requested time coverage [partial]: 32 of 200 rows with unambiguous time values have interval overlap with 2002-01-01 to 2007-12-31. Some observations are coarser than the requested grain; finer coverage has not been established. Requested temporal grain: day (explicit). Observed temporal grain: year. Sample time intervals span 1952-01-01 to 2007-12-31 in 200 of 200 rows using year. These observations do not establish full dataset coverage.
- **Consider comparisons at documented observation times** (Explicitly changes the question). A different question may be possible if you choose to use the source's documented observation times. First confirm the actual observation times and sampling frequency from source documentation. If useful for your purpose, explicitly revise the brief to compare those observations and run a new audit. Year precision alone does not establish annual sampling or any regular interval.
  - Recorded check: Requested time coverage [partial]: 32 of 200 rows with unambiguous time values have interval overlap with 2002-01-01 to 2007-12-31. Some observations are coarser than the requested grain; finer coverage has not been established. Requested temporal grain: day (explicit). Observed temporal grain: year. Sample time intervals span 1952-01-01 to 2007-12-31 in 200 of 200 rows using year. These observations do not establish full dataset coverage.

## Verified service receipts

```json
[
  {
    "route_id": "exa:post:/search",
    "provider_id": "exa",
    "http_status": 200,
    "duration_ms": 889,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 7592,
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
  "mcp_calls": 6,
  "sample_fetches": 1,
  "cost_usd": null,
  "token_usage_source": "partial_provider_reports",
  "produck_credits": null,
  "token_usage_complete": false,
  "multi_service_verified": true,
  "model_backend": "api",
  "model_call_count_scope": "http_requests",
  "known_input_tokens": 42039,
  "known_output_tokens": 753,
  "known_total_tokens": 42792,
  "verified_provider_ids": [
    "exa",
    "firecrawl"
  ],
  "model_retries": 1
}

Unknown token or credit values are not zero. Sample-level checks cannot establish full dataset suitability.