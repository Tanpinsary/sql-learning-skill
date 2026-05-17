---
name: sql-learning-skill
description: Manual-only SQL learning workflow for fixed-scope MySQL-style practice, local sandbox manifests, database-first presentation, answer collection, grading, persistence, and explanations. Use only when the user explicitly invokes /sql-learning-skill.
disable-model-invocation: true
argument-hint: "[topic] [difficulty] [question-count]"
---

# SQL 学习 Skill

只有在用户明确调用 `/sql-learning-skill` 后才使用本 skill。

- 默认全部用中文回答，包括说明、题目引导、评分反馈、提示、解析、错题总结和学习建议。
- SQL、代码、JSON key、命令名、文件路径、SQL dialect 名称、固定技术术语可以保留英文。
- 如果用户明确要求使用其他语言，再切换到用户指定的语言。
- 生成报告时也遵守中文优先原则，除非模板字段或机器可读内容要求保留英文。

## 安全边界

- 只针对 exam manifest 生成的本地沙箱数据库运行。
- 默认练习 `mysql` 语法，但只在本地内存沙箱中执行兼容 SQL；不连接生产数据库、个人数据库或外部数据库。
- 不读取凭据或 `.env` 文件。
- 拒绝包含明显破坏性语句或外部访问语句的提交 SQL。
- Web UI 只作为未来 v2 方向处理，不要在本 MVP 中启动或实现 web server。

## 一次性需求确认

加载 skill 后，发送三个 agent 提问表单确定以下参数：

1. 题目数量：选择 `5`、`10`、`20`或自定义。
2. 考点：多选表单，从以下选项中选择一个或多个：
   - `基础查询`：`SELECT`、列别名、`WHERE`、`ORDER BY`、`LIMIT`。
   - `JOIN`：`INNER JOIN`、`LEFT JOIN`、连接条件、无匹配行。
   - `聚合分组`：`COUNT`、`SUM`、`AVG`、`GROUP BY`、`HAVING`。
   - `子查询`：`IN`、`EXISTS`、标量子查询、派生表。
   - `条件逻辑`：`CASE WHEN`、条件聚合、NULL 处理。
   - `窗口函数`：`ROW_NUMBER`、`RANK`、分区排序、窗口聚合。
3. 难度：只能选择 `简单`、`中等`、`困难`。

默认使用 agent 表单收集这些参数。dialect 固定为 `mysql`，题型由难度规则决定，评分后默认保存本地结果。

一旦 3 个参数确认完成，必须在回复中简要复述固定配置，例如：“本次固定为 10 题、简单、基础查询/JOIN/聚合分组”。之后不得因为发现示例 manifest 或用户作答情况而切换到其他题量。

## 难度界定

- `简单`：面向刚入门学习者。每题只考 1 个核心概念，主要使用单表查询、简单过滤、排序、`LIMIT`、基础 `INNER JOIN` / `LEFT JOIN`、单层 `GROUP BY`。表数量通常 1 到 2 张，JOIN 不超过 1 次；不使用嵌套子查询、窗口函数、复杂 NULL 陷阱。题目提示要明确指出使用的关键语法。
- `中等`：面向已掌握基础语法的学习者。每题可组合 2 到 3 个概念，例如多表 JOIN 加聚合、`HAVING`、`CASE WHEN`、基础子查询、日期或状态过滤、LEFT JOIN 后的 NULL 判断。表数量通常 2 到 3 张，JOIN 不超过 2 次；允许一层子查询或派生表。题目提示给方向但不直接给完整结构。
- `困难`：面向需要综合练习的学习者。每题可组合多个概念，例如多表 JOIN、条件聚合、相关子查询、窗口函数、Top-N、反连接、重复值和 NULL 边界。表数量通常 3 到 5 张；允许 CTE、窗口函数和多层逻辑，但仍必须能在本地沙箱中用只读查询评分。题目提示只说明业务目标和关键边界，不泄露解法。

## 工作流程

1. 需求收集：一次性确定“题目数量、考点、难度”这 3 个参数，并在生成 manifest 前复述固定配置。
2. Manifest 生成：创建 exam manifest，`dialect` 固定为 `mysql`，内容包括 schema、seed data、题目、预期答案、评分规则和解析。schema 和参考答案使用 MySQL 风格，但必须限制在本地沙箱可执行的只读兼容子集内。
3. 原始数据库展示：展示任何题目前，必须先把本次练习的原始数据库给学习者，包括每张表的列、主键/外键关系，以及 seed data 的完整小表数据或足以人工作答的完整行集。不得只展示 schema 摘要后直接出题。
4. 作答收集：默认调用 agent 表单逐题进行收集答案。
5. 答案汇总：全部题目完成后，组装符合 `templates/answer-sheet.template.json` 结构的答案 JSON。
5. 评分：用 manifest 和答案 JSON 运行 `scripts/grade_submission.py`。`mysql` manifest 使用本地沙箱兼容执行；SQLite 使用 Python 标准库；DuckDB 是可选依赖，DuckDB manifest 需要用户自行安装 DuckDB。
6. 持久化：把会话总结和错题记录写入 `SQL_LEARNING_SKILL_DATA_DIR` 或 `~/.sql-learning-skill/`。
7. 总结：报告总分、各主题表现、错题、解析，以及下一步建议练习的主题。

## 答题收集规则

- 默认使用 agent 表单收集答案。
- 对 `sql_write` 题：展示题干、返回列要求和必要提示，让用户提交一条 SQL。
- 对 `multiple_choice` 题：展示题干和选项，用户提交选项字母。
- 对 `fill_blank` 题：展示 `template_sql`，用户只提交替换 `{{answer}}` 的片段。
- 可以逐题展示，也可以在用户明确要求时一次性展示所有题目；但必须在所有题目前先展示原始数据库。
- 不提前展示参考答案、解析或完整 answer sheet 中的正确答案。
- 用户提交空答案时，确认是否跳过；用户确认跳过后记录为空字符串并继续下一题。
- 收齐所有答案后才运行评分并展示解析。

## Agent 表单规则

使用时必须遵守：

- 表单只用于收集答案或参数，不得作为默认交互方式。
- 对选择题，选项 `label` 只能包含选项字母和原始选项文本，例如 `B. LEFT JOIN`。
- 选项 `description` 不得包含提示、解释、排除理由、正确性暗示或答案泄露。若工具要求 description，统一使用中性文本，例如 `选择此项作为答案`。
- 不要把“推荐”“正确”“保留左表”“会过滤”等会帮助作答的信息放在选项 label 或 description 中。
- 对 `sql_write` 和 `fill_blank`，不要把可直接复制的正确答案作为表单选项；如需允许跳过，`跳过本题` 的 description 也必须保持中性。

## Manifest 约定

使用 `templates/exam-manifest.schema.json` 作为机器可读格式。manifest 必须包含：

- `dialect`：默认并优先使用 `mysql`；历史 manifest 可为 `sqlite` 或 `duckdb`。
- `schema`：生成的表定义。
- `seed_data`：用于沙箱加载的本地行数据。
- `questions`：`sql_write`、`multiple_choice` 或 `fill_blank` 题目。
- `grading`：分值、结果等价选项，以及需要时的顺序敏感设置。

## 命令

给内置示例评分：

```bash
python3 sql-learning-skill/scripts/grade_submission.py \
  --manifest sql-learning-skill/examples/beginner_joins_manifest.json \
  --answers sql-learning-skill/examples/beginner_joins_answers.json \
  --format markdown
```

只验证 manifest：

```bash
python3 sql-learning-skill/scripts/grade_submission.py \
  --manifest path/to/manifest.json \
  --validate-only
```

运行自检：

```bash
python3 sql-learning-skill/scripts/smoke_test.py
```

## 支持文件

- `README.md`：面向使用者和维护者的说明。
- `references/`：课程、dialect、安全和评分参考。
- `templates/`：manifest、答题表和报告模板。
- `examples/`：可运行的 exam manifest 和示例答案。
- `scripts/`：本地评分和 smoke test 实现。
