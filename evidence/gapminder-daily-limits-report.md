# DatasetFit report

Mode: **live** | Status: **completed**

Could the standard public Gapminder table support DAILY country-level life expectancy and GDP analysis in 2000? Inspect the standard Gapminder CSV, compare it with source documentation using multiple relevant services, and make the temporal-resolution mismatch explicit. Do not substitute another dataset or invent daily rows. I need country, year, lifeExp, and gdpPercap.

No. The standard Gapminder table contains all four requested columns, but its documented observations occur every five years from 1952 through 2007. The sequence jumps from 1997 to 2002, excluding 2000 entirely. Daily country-level analysis for 2000 is unsupported. Exa discovery and Firecrawl inspection of the CSV and package documentation produced consistent evidence. Full-file validation was not performed.

Next-step advice: Suggested next steps are advice derived from recorded checks, not new findings. No new inspection or service call was made to produce them. The original brief is unchanged; any proposed change to the question requires your choice.

## Original brief

```json
{
  "question": "Could the standard public Gapminder table support DAILY country-level life expectancy and GDP analysis in 2000? Inspect the standard Gapminder CSV, compare it with source documentation using multiple relevant services, and make the temporal-resolution mismatch explicit. Do not substitute another dataset or invent daily rows. I need country, year, lifeExp, and gdpPercap.",
  "region": "",
  "start_date": "2000-01-01",
  "end_date": "2000-12-31",
  "required_columns": [
    "country",
    "year",
    "lifeExp",
    "gdpPercap"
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
        "country_name"
      ],
      "kind": "text"
    },
    {
      "concept": "year",
      "columns": [
        "year",
        "Year"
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
    },
    {
      "concept": "GDP per capita",
      "columns": [
        "gdpPercap",
        "gdp_per_capita"
      ],
      "kind": "number"
    }
  ],
  "time_grain": "day",
  "date_columns": [
    "date",
    "year"
  ],
  "geography_columns": [
    "country",
    "country_name"
  ],
  "notes": [
    "Daily country-level observations are required from 2000-01-01 through 2000-12-31.",
    "A year field alone cannot establish daily resolution. Verify the observation interval and whether 2000 is represented.",
    "Compare the standard Gapminder CSV with source documentation across multiple relevant services, including measurement units.",
    "Do not substitute another dataset, interpolate observations, or invent daily rows."
  ]
}
```

## Gapminder standard country-level table

Fit: partial. Sample checks completed against the listed requirements. Meaning, units, complete coverage, and provenance still need review.

Source: [Recorded source](<https://jennybc.github.io/gapminder/reference/gapminder.html>)
Data: [Recorded data download](<https://raw.githubusercontent.com/jstaf/gapminder/master/gapminder/gapminder.csv>)
Published license statement (not legal clearance): Unknown

### Source evidence

- [Official R package documentation covering provenance, observation intervals, dimensions and measurement units](<https://jennybc.github.io/gapminder/reference/gapminder.html>)
- [Public CSV inspected through Firecrawl, showing the required columns and consecutive observations in 1997 and 2002](<https://raw.githubusercontent.com/jstaf/gapminder/master/gapminder/gapminder.csv>)

- Published claims [unknown]: The R package documentation describes a Gapminder excerpt containing 1,704 rows, 142 countries and six variables, covering 1952–2007 at five-year intervals. It defines lifeExp as life expectancy at birth in years and gdpPercap as GDP per capita in inflation-adjusted US dollars. The inspected CSV header contains country, continent, year, lifeExp, pop and gdpPercap. Visible country records follow the documented five-year sequence.
- Parseable sample [pass]: Inspected 200 rows and 6 columns.
- Required columns [pass]: All explicitly requested columns are present in the inspected sample.
- Question requirement: country [pass]: Model-inferred mapping for country: observed column country. 200 nonempty sample values were observed. Their semantic meaning and analytical suitability remain unverified.
- Question requirement: year [pass]: Model-inferred mapping for year: observed column year. 200 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Question requirement: life expectancy [pass]: Model-inferred mapping for life expectancy: observed column lifeExp. 200 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Question requirement: GDP per capita [pass]: Model-inferred mapping for GDP per capita: observed column gdpPercap. 200 of 200 nonempty sample values are finite numeric values. This does not verify units, meaning, or analytical suitability.
- Missing values [pass]: 0 of 1200 inspected cells are empty; this is sample-only.
- Duplicate rows [pass]: 0 identical rows in the inspected sample; primary-key uniqueness was not inferred.
- Requested time coverage [unknown]: 0 of 200 rows with parseable time values have interval overlap with 2000-01-01 to 2000-12-31. This bounded sample may omit later or other records; non-overlap does not reject the full dataset. Some observations are coarser than the requested grain; finer coverage has not been established. Requested temporal grain: day (explicit). Observed temporal grain: year. Sample time intervals span 1952-01-01 to 2007-12-31 in 200 of 200 rows using year. These observations do not establish full dataset coverage.
- Requested geography [unknown]: No requested geographic constraint.

Limitations:
- Sample checks do not verify the complete dataset.
- The documented five-year observation interval cannot support daily analysis from 2000-01-01 through 2000-12-31.
- The documented observation sequence excludes 2000. The CSV has a year field but no daily date field.
- The CSV inspection was truncated. Whole-file completeness and equivalence to the documented R table were not independently verified.

### What can I do instead?

- **Keep the daily question** (Preserves the original question). The recorded time check has not established the finer resolution the question needs. Preserve the original question and source restrictions. Check whether permitted sources provide observations at the requested resolution; if they do not, report that limitation. Changing the permitted source or dataset requires your explicit choice. Verify timestamp definitions and actual sampling frequency; interpolation would not create newly observed measurements.
  - Recorded check: Requested time coverage [unknown]: 0 of 200 rows with parseable time values have interval overlap with 2000-01-01 to 2000-12-31. This bounded sample may omit later or other records; non-overlap does not reject the full dataset. Some observations are coarser than the requested grain; finer coverage has not been established. Requested temporal grain: day (explicit). Observed temporal grain: year. Sample time intervals span 1952-01-01 to 2007-12-31 in 200 of 200 rows using year. These observations do not establish full dataset coverage.
- **Consider comparisons at documented observation times** (Explicitly changes the question). A different question may be possible if you choose to use the source's documented observation times. First confirm the actual observation times and sampling frequency from source documentation. If useful for your purpose, explicitly revise the brief to compare those observations and run a new audit. Year precision alone does not establish annual sampling or any regular interval.
  - Recorded check: Requested time coverage [unknown]: 0 of 200 rows with parseable time values have interval overlap with 2000-01-01 to 2000-12-31. This bounded sample may omit later or other records; non-overlap does not reject the full dataset. Some observations are coarser than the requested grain; finer coverage has not been established. Requested temporal grain: day (explicit). Observed temporal grain: year. Sample time intervals span 1952-01-01 to 2007-12-31 in 200 of 200 rows using year. These observations do not establish full dataset coverage.
- **Inspect a sample focused on the requested dates and places** (Preserves the original question). The recorded checks do not establish the requested time or geographic coverage. Verify the time and geographic column definitions, then obtain a filtered or representative sample for the requested dates and places and inspect it. Missing matches in a bounded sample do not rule out the complete dataset; do not change the requested coverage silently.
  - Recorded check: Requested time coverage [unknown]: 0 of 200 rows with parseable time values have interval overlap with 2000-01-01 to 2000-12-31. This bounded sample may omit later or other records; non-overlap does not reject the full dataset. Some observations are coarser than the requested grain; finer coverage has not been established. Requested temporal grain: day (explicit). Observed temporal grain: year. Sample time intervals span 1952-01-01 to 2007-12-31 in 200 of 200 rows using year. These observations do not establish full dataset coverage.

## Verified service receipts

```json
[
  {
    "route_id": "exa:post:/search",
    "provider_id": "exa",
    "http_status": 200,
    "duration_ms": 2216,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 1124,
    "router_succeeded": true,
    "succeeded": true,
    "evidence_source": "application_controlled_router_call",
    "reason": "The fixed application call returned a matching route and a successful HTTP status."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 502,
    "duration_ms": 1484,
    "router_succeeded": false,
    "succeeded": false,
    "evidence_source": "application_controlled_router_call",
    "reason": "The MCP/router envelope did not establish successful execution."
  },
  {
    "route_id": "firecrawl:post:/scrape",
    "provider_id": "firecrawl",
    "http_status": 200,
    "duration_ms": 997,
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
  "known_input_tokens": 108934,
  "known_output_tokens": 1479,
  "verified_provider_ids": [
    "exa",
    "firecrawl"
  ]
}

Unknown token or credit values are not zero. Sample-level checks cannot establish full dataset suitability.
