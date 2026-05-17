# Session Summary Template

- `session_id`: manifest session identifier.
- `completed_at`: UTC timestamp written by the grader.
- `dialect`: usually `mysql`; legacy manifests may use `sqlite` or `duckdb`.
- `difficulty`: manifest difficulty.
- `score`: earned points, total points, and percentage.
- `topics`: topic list from the manifest.
- `wrong_answers`: missed or partially correct question IDs with topics and explanations.
- `records_path`: local persistence directory.
