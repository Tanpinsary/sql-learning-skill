# 安全参考

本 skill 只用于生成的学习数据库。

## 允许

- 把 manifest 定义的 schema 加载到内存数据库或临时本地数据库。
- 运行 manifest 中的参考 SQL。
- 在完成破坏性语句检查后运行学习者提交的 SQL。
- 将总结和错题记录持久化到本地用户数据目录。

## 禁止

- 连接真实数据库或外部数据库。
- 读取 `.env` 文件、凭据、keychain 或数据库 URL。
- 运行由学习者 SQL 拼接出来的 shell 命令。
- 在 MVP 中启动 web server。
- 执行学习者提交的 DDL、DML、`ATTACH`、`PRAGMA`、shell escape，或文件和数据库导入语句。

## 提交 SQL 的防护规则

评分脚本会拒绝包含明显破坏性或外部访问 token 的学习者 SQL，例如 `DROP`、`DELETE`、`UPDATE`、`INSERT`、`ALTER`、`CREATE`、`ATTACH`、`DETACH`、`PRAGMA`、`VACUUM`、`REINDEX` 和 dot commands。

SQL 沙箱不是用来运行不可信恶意代码的安全边界。它只是学习练习的安全层，本 skill 永远不应该对有价值的数据执行 SQL。
