# 实验输出附录

[文档导航](../README.md) · [故障案例](../incidents.md) · [历史编号对照](../archive/README.md)

以下是已脱敏的历史输出。日志中的编号、路径和措辞保留采样时的样子。某些探针依赖私人数据库、宿主进程或特定版本，不是通用安装脚本。

| 问题 | 可以直接查看的记录 |
| --- | --- |
| 引号会不会改变匹配？ | [严格匹配与两级匹配](quote_divergence.txt) |
| 只看主库会漏掉什么？ | [SQLite WAL 和修改时间](wal_mtime_probe.txt) |
| 路径非法与文件不存在有何不同？ | [正则探针](path_regex_probe.txt) · [逐条判据](reverify_acceptance_spec.txt) · [ASCII 路径](reverify_foreman_plane_ascii.json) · [中文路径](reverify_foreman_plane_chinese.json) |
| 为什么看不到宿主机的文件和进程？ | [沙箱隔离探针](sandbox_isolation_probe.txt) |
| 文件被改写后旧摘要还能通过吗？ | [摘要变化实验](evidence_sha_probe.txt) |
| 手册的引文和脱敏统计来自哪里？ | [引文核对](handbook_quote_check.txt) · [历史扫描](opensource_scan.txt) |
| 当时的自检结果是什么？ | [控制台日志](reverify_run_all_checks.log) · [复验说明](../archive/path-check.md) |

[历史复验脚本](reverify_run.sh)的输入路径已随归档调整。它需要额外的判据模块，运行会覆盖目录中的复验输出；一般读者请用[首页的自检命令](../../README.md)，不要用它重建历史证据。
