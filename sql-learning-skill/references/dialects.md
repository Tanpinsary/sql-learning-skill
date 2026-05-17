# Dialect 参考

MVP 通过同一种 manifest 结构支持 MySQL 风格练习、SQLite 和 DuckDB。默认生成 `mysql` dialect，但评分仍在本地内存沙箱中执行兼容 SQL，不连接外部 MySQL。

## MySQL

- 默认 dialect。
- 用于练习 MySQL 风格语法和命名习惯。
- 当前 MVP 不连接 MySQL server；评分脚本使用本地内存沙箱执行兼容的只读查询。
- 生成题目时优先使用可移植 SQL：`SELECT`、`WHERE`、`ORDER BY`、`LIMIT`、JOIN、聚合、`HAVING`、`CASE WHEN`、基础子查询和常见窗口函数。
- 避免依赖本地沙箱无法执行的 MySQL 专属函数或语法，例如反引号强依赖、`DATE_FORMAT`、`INTERVAL` 日期运算、用户变量、存储过程和 DDL/DML 题目。

## SQLite

- 历史示例和本地兼容执行 dialect。
- 使用 Python 标准库中的 `sqlite3`。
- 适合 beginner 和 intermediate SQL 练习。
- 使用可移植类型：`integer`、`real`、`text`，以及用 ISO text 表示的 `date`。
- 除非题目明确教学某个 dialect 专属函数，否则避免使用这类函数。

## Manifest 指引

- 新生成练习默认将 `dialect` 设为 `mysql`。历史或调试场景可使用 `sqlite` 或 `duckdb`。
- 保证参考 SQL 对声明的 dialect 有效。
- 不要把 DuckDB manifest 静默降级为 SQLite，因为二者语义可能不同。
