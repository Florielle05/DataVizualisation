# Data quality report

Generated automatically by `prepare_data.py`. One column per year.

|                            | 2026       | 2025       | 2024       | 2023       |
|:---------------------------|:-----------|:-----------|:-----------|:-----------|
| plv_rows                   | 232279     | 409398     | 408520     | 411970     |
| plv_exact_duplicates       | 0          | 0          | 0          | 0          |
| plv_distinct_samples       | 179794     | 295134     | 291616     | 292739     |
| plv_missing_date           | 0          | 0          | 0          | 0          |
| plv_missing_conformity     | 2          | 4          | 3          | 1          |
| plv_upstream_samples_share | 0.3037     | 0.4575     | 0.4639     | 0.4628     |
| plv_rows_kept              | 232277     | 409394     | 408517     | 411969     |
| first_date                 | 2026-01-02 | 2025-01-02 | 2024-01-02 | 2023-01-02 |
| last_date                  | 2026-09-30 | 2025-12-31 | 2024-12-31 | 2023-12-31 |
| results_with_limit         | 5262282    | 6764889    | 6993417    | 7153457    |
| results_missing_value      | 5889       | 33395      | 4740       | 7079       |
| results_negative_value     | 3          | 0          | 1          | 0          |
| results_unparsed_limit     | 0          | 0          | 0          | 0          |
| results_exact_duplicates   | 32         | 860        | 684        | 135        |
| com_udi_rows               | 49503      | 49805      | 49672      | 49673      |
| com_udi_duplicates         | 3166       | 3162       | 3117       | 3157       |
| communes                   | 34815      | 34818      | 34861      | 34857      |
| communes_without_sample    | 0          | 1          | 0          | 0          |
| udi_without_commune        | 0          | 0          | 0          | 0          |

Reading guide:
- `plv_rows` vs `plv_distinct_samples`: a single sample can be attached to several
  distribution units (UDI), so the PLV file repeats it. National counts are done on
  distinct samples, UDI counts on (sample, UDI) pairs.
- `plv_upstream_samples_share`: share of samples taken upstream (treatment plant,
  catchment) and reported on the UDI. The ministry considers them representative.
- `results_missing_value` / `results_negative_value`: dropped before computing
  exceedances.
- `communes_without_sample`: communes listed in the commune/UDI file whose UDI had no
  sample in the year (small networks are sampled less often).