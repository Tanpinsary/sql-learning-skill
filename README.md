# SQL Learning Skill Project

2024 级数据库大作业——简易的 SQL 学习 skill

The skill lives in [`sql-learning-skill/`](sql-learning-skill/) and is designed for explicit invocation only. It provides an agent-form SQL practice workflow, manifest-based exercises, local sandbox grading, and persistent learning records.

## Smoke Check

Run the included SQLite example and self-check without installing third-party packages:

```bash
python3 sql-learning-skill/scripts/smoke_test.py
```

Run the grader directly:

```bash
python3 sql-learning-skill/scripts/grade_submission.py \
  --manifest sql-learning-skill/examples/beginner_joins_manifest.json \
  --answers sql-learning-skill/examples/beginner_joins_answers.json \
  --format markdown
```

Persistent records default to `~/.sql-learning-skill/`. Override with `SQL_LEARNING_SKILL_DATA_DIR` for tests or isolated runs.
