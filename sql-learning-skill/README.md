# sql-learning-skill

`sql-learning-skill` 是一个手动调用的外部 skill，用于固定流程的 MySQL 风格 SQL 练习。它会引导模型一次性确定练习范围、生成 exam manifest、先展示原始数据库、收集答案、本地沙箱评分、结果持久化，以及简明的学习总结。

## MVP 包含什么

- 仅手动调用的 skill 定义，保留 `disable-model-invocation: true`。
- Agent 对话优先工作流，不提供 Web UI，也不启动 server。
- Exam manifest 格式，用于描述 schema、seed data、题目、评分规则和解析。
- 默认生成 `mysql` dialect 的练习；评分时只使用本地内存沙箱兼容执行，不连接外部 MySQL。
- 通过 Python 标准库完成 SQLite 评分。
- 安装 `duckdb` 后可选支持 DuckDB 评分。
- 本地持久化会话记录和错题记录。
- 可运行的 SQLite 示例和 smoke test。

## 本地数据目录

评分脚本会把持久化记录写入：

```text
~/.sql-learning-skill/
```

可以用下面的环境变量改写保存位置：

```bash
export SQL_LEARNING_SKILL_DATA_DIR=/tmp/sql-learning-skill-data
```

MVP 会写入这些文件：

- `sessions.jsonl`：每次评分会话一条 JSON object。
- `wrong_answers.jsonl`：每道错误或部分正确的题目一条 JSON object。
- `last_report.md` 或 `last_report.json`：最近一次输出的报告。

## 运行流程

1. 一次性确定 3 项：题目数量（`5`、`10`、`20`）、考点、难度（`简单`、`中等`、`困难`）。题目数量必须在生成 manifest 前固定，后续不得切换。
2. 使用 `templates/exam-manifest.schema.json` 和 `references/` 中的参考资料生成 manifest。
3. `dialect` 默认设为 `mysql`，题目限制在本地沙箱可执行的只读兼容子集内。
4. 展示任何题目前，先展示本次练习的原始数据库：表结构、主键/外键关系和 seed data。
5. 默认用普通对话收集答案；只有用户明确要求时才使用 agent 表单。可逐题收集，也可按答案 JSON 一次性收集。
6. 收齐后组装符合 `templates/answer-sheet.template.json` 结构的答案 JSON。
7. 在本地运行评分脚本并保存结果。
8. 总结结果，并指出学习者的薄弱主题。

## Agent 表单限制

- 不要默认使用 agent 表单收集参数或答案。
- 只有用户明确要求“用表单”“agent 表单”或类似交互时才使用。
- 表单选项不得在 `description` 中给提示、解释、排除理由或正确性暗示。
- 选择题选项只展示选项字母和原始选项文本；如果工具强制要求 description，使用 `选择此项作为答案` 这类中性描述。
- `sql_write` 和 `fill_blank` 题不得把可直接复制的正确答案做成表单选项。

## 固定选项

- 题目数量：`5`、`10`、`20`。
- 考点：`基础查询`、`JOIN`、`聚合分组`、`子查询`、`条件逻辑`、`窗口函数`。
- 难度：`简单`、`中等`、`困难`。

## 难度边界

- `简单`：每题只考 1 个核心概念，主要使用单表查询、简单过滤、排序、`LIMIT`、基础 JOIN 或单层聚合。
- `中等`：每题组合 2 到 3 个概念，例如多表 JOIN 加聚合、`HAVING`、`CASE WHEN`、基础子查询和 NULL 判断。
- `困难`：综合多表 JOIN、条件聚合、相关子查询、窗口函数、Top-N、反连接、重复值和 NULL 边界。

## 示例

```bash
python3 scripts/grade_submission.py \
  --manifest examples/beginner_joins_manifest.json \
  --answers examples/beginner_joins_answers.json \
  --format markdown
```

在仓库根目录运行 smoke test：

```bash
python3 sql-learning-skill/scripts/smoke_test.py
```

## DuckDB

DuckDB 是可选依赖。对于包含 `"dialect": "duckdb"` 的 manifest，如有需要请自行安装 DuckDB：

```bash
python3 -m pip install duckdb
```

如果缺少 DuckDB，评分脚本会输出清楚的依赖提示并退出。SQLite manifest 不需要 DuckDB。

## Web UI 状态

本 MVP 没有实现 Web UI。基于浏览器的答题 UI 只作为可能的 v2 扩展记录，未来可以复用同一套 manifest 和 answer sheet 格式。
