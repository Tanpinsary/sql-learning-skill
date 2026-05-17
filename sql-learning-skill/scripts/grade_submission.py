#!/usr/bin/env python3
"""Grade sql-learning-skill answer sheets against local exam manifests."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


SUPPORTED_DIALECTS = {"mysql", "sqlite", "duckdb"}
SUPPORTED_QUESTION_TYPES = {"sql_write", "multiple_choice", "fill_blank"}
DESTRUCTIVE_PATTERN = re.compile(
    r"(^|[^a-z_])(attach|alter|create|delete|detach|drop|insert|pragma|reindex|replace|update|vacuum|\.read|\.open|\.shell)([^a-z_]|$)",
    re.IGNORECASE,
)
DEFAULT_TIMEOUT_SECONDS = 2


class ManifestError(ValueError):
    pass


class UnsafeSqlError(ValueError):
    pass


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[list[Any]]


def main() -> int:
    parser = argparse.ArgumentParser(description="Grade a SQL learning answer sheet.")
    parser.add_argument("--manifest", required=True, help="Path to exam manifest JSON.")
    parser.add_argument("--answers", help="Path to answer-sheet JSON.")
    parser.add_argument("--format", choices=["json", "markdown"], default="json")
    parser.add_argument("--validate-only", action="store_true", help="Validate manifest and exit.")
    parser.add_argument("--no-persist", action="store_true", help="Do not write local learning records.")
    args = parser.parse_args()

    try:
        manifest = load_json(Path(args.manifest))
        validate_manifest(manifest)
        if args.validate_only:
            print(json.dumps({"ok": True, "message": "manifest is valid"}, indent=2))
            return 0
        if not args.answers:
            raise ManifestError("--answers is required unless --validate-only is used")
        answers = load_json(Path(args.answers))
        report = grade_submission(manifest, answers)
        if not args.no_persist:
            persist_report(report)
        if args.format == "markdown":
            print(render_markdown(report))
        else:
            print(json.dumps(report, indent=2, sort_keys=True))
        return 0 if report["earned_points"] == report["total_points"] else 1
    except MissingDuckDBError as exc:
        print(f"DuckDB dependency missing: {exc}", file=sys.stderr)
        return 2
    except (ManifestError, UnsafeSqlError, OSError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


class MissingDuckDBError(RuntimeError):
    pass


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ManifestError(f"{path} must contain a JSON object")
    return value


def validate_manifest(manifest: dict[str, Any]) -> None:
    required = ["session_id", "dialect", "difficulty", "topics", "schema", "seed_data", "questions"]
    missing = [field for field in required if field not in manifest]
    if missing:
        raise ManifestError(f"manifest missing required fields: {', '.join(missing)}")
    if manifest["dialect"] not in SUPPORTED_DIALECTS:
        raise ManifestError(f"unsupported dialect: {manifest['dialect']}")
    if not isinstance(manifest["schema"], list) or not manifest["schema"]:
        raise ManifestError("manifest schema must be a non-empty list")
    if not isinstance(manifest["seed_data"], dict):
        raise ManifestError("manifest seed_data must be an object")
    if not isinstance(manifest["questions"], list) or not manifest["questions"]:
        raise ManifestError("manifest questions must be a non-empty list")
    table_names = set()
    for table in manifest["schema"]:
        validate_table_definition(table)
        table_names.add(table["table"])
    unknown_seed_tables = set(manifest["seed_data"]) - table_names
    if unknown_seed_tables:
        raise ManifestError(f"seed_data references unknown tables: {sorted(unknown_seed_tables)}")
    question_ids = set()
    for question in manifest["questions"]:
        validate_question(question)
        if question["id"] in question_ids:
            raise ManifestError(f"duplicate question id: {question['id']}")
        question_ids.add(question["id"])


def validate_table_definition(table: dict[str, Any]) -> None:
    if not isinstance(table, dict) or not table.get("table"):
        raise ManifestError("each schema item needs a table name")
    validate_identifier(table["table"], "table")
    columns = table.get("columns")
    if not isinstance(columns, list) or not columns:
        raise ManifestError(f"table {table['table']} needs columns")
    column_names = set()
    for column in columns:
        if not isinstance(column, dict) or not column.get("name") or not column.get("type"):
            raise ManifestError(f"table {table['table']} has an invalid column")
        validate_identifier(column["name"], "column")
        column_names.add(column["name"])
    if len(column_names) != len(columns):
        raise ManifestError(f"table {table['table']} has duplicate columns")


def validate_question(question: dict[str, Any]) -> None:
    for field in ["id", "type", "prompt", "grading", "explanation"]:
        if field not in question:
            raise ManifestError(f"question missing required field: {field}")
    if question["type"] not in SUPPORTED_QUESTION_TYPES:
        raise ManifestError(f"question {question['id']} has unsupported type {question['type']}")
    grading = question["grading"]
    if not isinstance(grading, dict) or "points" not in grading or "method" not in grading:
        raise ManifestError(f"question {question['id']} has invalid grading")
    if question["type"] == "multiple_choice" and "correct_option" not in question:
        raise ManifestError(f"question {question['id']} needs correct_option")
    if question["type"] == "sql_write" and "expected_sql" not in question:
        raise ManifestError(f"question {question['id']} needs expected_sql")
    if question["type"] == "fill_blank":
        if "template_sql" not in question or "expected_sql" not in question:
            raise ManifestError(f"question {question['id']} needs template_sql and expected_sql")
        if "{{answer}}" not in question["template_sql"]:
            raise ManifestError(f"question {question['id']} template_sql must include {{{{answer}}}}")


def validate_identifier(value: str, kind: str) -> None:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ManifestError(f"invalid {kind} identifier: {value}")


def grade_submission(manifest: dict[str, Any], answer_sheet: dict[str, Any]) -> dict[str, Any]:
    if answer_sheet.get("session_id") != manifest["session_id"]:
        raise ManifestError("answer sheet session_id does not match manifest")
    answers = answer_sheet.get("answers")
    if not isinstance(answers, dict):
        raise ManifestError("answer sheet must include answers object")

    connection = prepare_database(manifest)
    try:
        question_results = []
        for question in manifest["questions"]:
            answer = answers.get(question["id"])
            question_results.append(grade_question(connection, question, answer))
    finally:
        connection.close()

    total_points = sum(float(result["points_possible"]) for result in question_results)
    earned_points = sum(float(result["points_earned"]) for result in question_results)
    weak_topics = sorted(
        {
            topic
            for result in question_results
            if result["points_earned"] < result["points_possible"]
            for topic in result.get("topics", [])
        }
    )
    completed_at = dt.datetime.now(dt.timezone.utc).isoformat()
    return {
        "session_id": manifest["session_id"],
        "learner_id": answer_sheet.get("learner_id", "local-learner"),
        "completed_at": completed_at,
        "dialect": manifest["dialect"],
        "difficulty": manifest["difficulty"],
        "topics": manifest.get("topics", []),
        "earned_points": earned_points,
        "total_points": total_points,
        "percent": round((earned_points / total_points * 100) if total_points else 0, 2),
        "question_results": question_results,
        "weak_topics": weak_topics,
    }


def prepare_database(manifest: dict[str, Any]) -> Any:
    dialect = manifest["dialect"]
    if dialect in {"mysql", "sqlite"}:
        connection = sqlite3.connect(":memory:")
        connection.row_factory = sqlite3.Row
    elif dialect == "duckdb":
        try:
            import duckdb  # type: ignore[import-not-found]
        except ImportError as exc:
            raise MissingDuckDBError("install the optional 'duckdb' package to grade DuckDB manifests") from exc
        connection = duckdb.connect(database=":memory:")
    else:
        raise ManifestError(f"unsupported dialect: {dialect}")
    load_schema(connection, manifest["schema"])
    load_seed_data(connection, manifest["schema"], manifest["seed_data"])
    return connection


def load_schema(connection: Any, schema: list[dict[str, Any]]) -> None:
    for table in schema:
        column_sql = []
        for column in table["columns"]:
            definition = f"{quote_identifier(column['name'])} {column['type']}"
            if column.get("primary_key"):
                definition += " PRIMARY KEY"
            if column.get("not_null"):
                definition += " NOT NULL"
            if column.get("references"):
                ref_table, ref_column = column["references"].split(".", 1)
                validate_identifier(ref_table, "reference table")
                validate_identifier(ref_column, "reference column")
                definition += f" REFERENCES {quote_identifier(ref_table)}({quote_identifier(ref_column)})"
            column_sql.append(definition)
        sql = f"CREATE TABLE {quote_identifier(table['table'])} ({', '.join(column_sql)})"
        connection.execute(sql)


def load_seed_data(connection: Any, schema: list[dict[str, Any]], seed_data: dict[str, list[dict[str, Any]]]) -> None:
    column_map = {table["table"]: [column["name"] for column in table["columns"]] for table in schema}
    for table_name, rows in seed_data.items():
        if not rows:
            continue
        columns = column_map[table_name]
        placeholders = ", ".join(["?"] * len(columns))
        sql = f"INSERT INTO {quote_identifier(table_name)} ({', '.join(quote_identifier(c) for c in columns)}) VALUES ({placeholders})"
        values = [[row.get(column) for column in columns] for row in rows]
        connection.executemany(sql, values)


def quote_identifier(value: str) -> str:
    validate_identifier(value, "identifier")
    return f'"{value}"'


def grade_question(connection: Any, question: dict[str, Any], answer: Any) -> dict[str, Any]:
    points_possible = float(question["grading"]["points"])
    base = {
        "id": question["id"],
        "type": question["type"],
        "topics": question.get("topics", []),
        "points_possible": points_possible,
        "explanation": question["explanation"],
    }
    if answer is None or str(answer).strip() == "":
        return {**base, "status": "missing", "points_earned": 0.0, "message": "No answer submitted."}
    if question["type"] == "multiple_choice":
        correct = normalize_choice(answer) == normalize_choice(question["correct_option"])
        return {
            **base,
            "status": "correct" if correct else "incorrect",
            "points_earned": points_possible if correct else 0.0,
            "message": "Choice matches the answer key." if correct else f"Expected {question['correct_option']}.",
        }
    if question["type"] == "sql_write":
        return grade_sql_equivalence(connection, question, str(answer), base)
    if question["type"] == "fill_blank":
        submitted_sql = question["template_sql"].replace("{{answer}}", str(answer))
        return grade_sql_equivalence(connection, question, submitted_sql, base)
    raise ManifestError(f"unsupported question type: {question['type']}")


def normalize_choice(answer: Any) -> str:
    return str(answer).strip().upper()


def grade_sql_equivalence(connection: Any, question: dict[str, Any], submitted_sql: str, base: dict[str, Any]) -> dict[str, Any]:
    try:
        ensure_safe_submitted_sql(submitted_sql)
        expected = execute_query(connection, question["expected_sql"], trusted=True)
        actual = execute_query(connection, submitted_sql, trusted=False)
        comparison = compare_results(expected, actual, bool(question["grading"].get("order_sensitive", False)))
    except UnsafeSqlError as exc:
        return {**base, "status": "unsafe", "points_earned": 0.0, "message": str(exc)}
    except Exception as exc:  # noqa: BLE001 - report learner SQL failures without crashing the session.
        return {**base, "status": "error", "points_earned": 0.0, "message": str(exc)}

    if comparison["matches"]:
        return {**base, "status": "correct", "points_earned": base["points_possible"], "message": "Result matches reference SQL."}
    partial = partial_credit(expected, actual, base["points_possible"])
    return {
        **base,
        "status": "partial" if partial > 0 else "incorrect",
        "points_earned": partial,
        "message": comparison["message"],
        "expected": expected.__dict__,
        "actual": actual.__dict__,
    }


def ensure_safe_submitted_sql(sql: str) -> None:
    stripped = sql.strip()
    if not stripped:
        raise UnsafeSqlError("Submitted SQL is empty.")
    if DESTRUCTIVE_PATTERN.search(stripped):
        raise UnsafeSqlError("Submitted SQL contains a blocked destructive or external-access statement.")
    statements = [part.strip() for part in stripped.split(";") if part.strip()]
    if len(statements) != 1:
        raise UnsafeSqlError("Submitted SQL must contain exactly one statement.")
    if not re.match(r"^(with|select)\b", statements[0], re.IGNORECASE):
        raise UnsafeSqlError("Submitted SQL must be a SELECT or WITH query.")


def execute_query(connection: Any, sql: str, trusted: bool) -> QueryResult:
    if not trusted:
        ensure_safe_submitted_sql(sql)
    if isinstance(connection, sqlite3.Connection):
        previous_progress_handler = getattr(connection, "set_progress_handler")
        previous_progress_handler(lambda: 1, 100000)
        try:
            cursor = connection.execute(sql)
            rows = cursor.fetchmany(1001)
        finally:
            previous_progress_handler(None, 0)
    else:
        cursor = connection.execute(sql)
        rows = cursor.fetchmany(1001)
    if len(rows) > 1000:
        raise ManifestError("query returned more than 1000 rows; refusing to grade oversized result")
    columns = [description[0] for description in cursor.description or []]
    return QueryResult(columns=columns, rows=[normalize_row(row) for row in rows])


def normalize_row(row: Any) -> list[Any]:
    if isinstance(row, sqlite3.Row):
        return [normalize_value(row[key]) for key in row.keys()]
    return [normalize_value(value) for value in row]


def normalize_value(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 8)
    return value


def compare_results(expected: QueryResult, actual: QueryResult, order_sensitive: bool) -> dict[str, Any]:
    if expected.columns != actual.columns:
        return {"matches": False, "message": f"Column mismatch. Expected {expected.columns}, got {actual.columns}."}
    if order_sensitive:
        if expected.rows == actual.rows:
            return {"matches": True, "message": "Result matches."}
        return {"matches": False, "message": "Rows differ or appear in the wrong order."}
    expected_rows = sorted(row_sort_key(row) for row in expected.rows)
    actual_rows = sorted(row_sort_key(row) for row in actual.rows)
    if expected_rows == actual_rows:
        return {"matches": True, "message": "Result matches."}
    return {"matches": False, "message": f"Rows differ. Expected {len(expected.rows)} rows, got {len(actual.rows)} rows."}


def row_sort_key(row: Iterable[Any]) -> str:
    return json.dumps(list(row), sort_keys=True, default=str)


def partial_credit(expected: QueryResult, actual: QueryResult, points_possible: float) -> float:
    if expected.columns != actual.columns:
        return 0.0
    expected_set = {row_sort_key(row) for row in expected.rows}
    actual_set = {row_sort_key(row) for row in actual.rows}
    if not expected_set:
        return 0.0
    overlap = len(expected_set & actual_set) / len(expected_set)
    return round(points_possible * min(overlap, 0.5), 2)


def persist_report(report: dict[str, Any]) -> Path:
    data_dir = get_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    append_jsonl(data_dir / "sessions.jsonl", session_record(report))
    for result in report["question_results"]:
        if result["points_earned"] < result["points_possible"]:
            append_jsonl(data_dir / "wrong_answers.jsonl", wrong_answer_record(report, result))
    (data_dir / "last_report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (data_dir / "last_report.md").write_text(render_markdown(report), encoding="utf-8")
    return data_dir


def get_data_dir() -> Path:
    raw_path = os.environ.get("SQL_LEARNING_SKILL_DATA_DIR")
    if raw_path:
        return Path(raw_path).expanduser()
    return Path.home() / ".sql-learning-skill"


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def session_record(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "session_id": report["session_id"],
        "learner_id": report["learner_id"],
        "completed_at": report["completed_at"],
        "dialect": report["dialect"],
        "difficulty": report["difficulty"],
        "topics": report["topics"],
        "earned_points": report["earned_points"],
        "total_points": report["total_points"],
        "percent": report["percent"],
        "wrong_count": sum(1 for result in report["question_results"] if result["points_earned"] < result["points_possible"]),
    }


def wrong_answer_record(report: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    return {
        "session_id": report["session_id"],
        "learner_id": report["learner_id"],
        "completed_at": report["completed_at"],
        "question_id": result["id"],
        "status": result["status"],
        "topics": result.get("topics", []),
        "points_earned": result["points_earned"],
        "points_possible": result["points_possible"],
        "message": result["message"],
        "explanation": result["explanation"],
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# SQL Learning Session Report",
        "",
        f"- Session: `{report['session_id']}`",
        f"- Learner: `{report['learner_id']}`",
        f"- Dialect: `{report['dialect']}`",
        f"- Difficulty: `{report['difficulty']}`",
        f"- Score: {report['earned_points']} / {report['total_points']} ({report['percent']}%)",
        "",
        "## Question Results",
        "",
    ]
    for result in report["question_results"]:
        lines.extend(
            [
                f"### {result['id']}: {result['status']}",
                "",
                f"- Score: {result['points_earned']} / {result['points_possible']}",
                f"- Topics: {', '.join(result.get('topics', [])) or 'none'}",
                f"- Feedback: {result['message']}",
                f"- Explanation: {result['explanation']}",
                "",
            ]
        )
    weak_topics = ", ".join(report["weak_topics"]) if report["weak_topics"] else "None. Keep practicing with a harder set."
    lines.extend(["## Weak Topics", "", weak_topics, ""])
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
