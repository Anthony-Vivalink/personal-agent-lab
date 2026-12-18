# ASCII 路径复验（2026-11-14）

[档案目录](README.md) · [案例 ⑥](../incidents.md#path)

同一判据只换文件名：**ASCII 通过，中文在读文件前即被判 `acceptance_invalid`**。这是路径契约的限制，不是产物质量差异。
实际复验为 T-20261114-28；-27 被拦截，未执行。旧版两份文件当时同为 22,089 字节，SHA-256 `81734f191ebc063a421d263d008dbca3f770599a591f72a09f6fb57fb4e10b9f`，不能用来校验后来的脱敏版。

| 结论 | 原始证据 |
| --- | --- |
| 判定函数通过 ASCII 路径，字节门槛及四条 contains 均满足；中文路径非法 | [逐判据记录](../evidence/reverify_acceptance_spec.txt) |
| CLI 返回 0 / 3 | [ASCII 正例](../evidence/reverify_foreman_plane_ascii.json) · [中文对照](../evidence/reverify_foreman_plane_chinese.json) |
| 当时 33 条单测、18 个样本零差异，自检退出 0 | [历史日志](../evidence/reverify_run_all_checks.log) · [复验脚本（路径已更新）](../evidence/reverify_run.sh)（需要外部实现，会覆盖留档） |
| 平台库没有任务事件表，真实台账为追加式 JSONL | [手册对照组 4](../handbook.md) |

[原 423 行命令、指纹与勘误全文](https://github.com/Anthony-Vivalink/personal-agent-lab/blob/9866c53422ddb00ab293a9a9524bccab31c7d93f/docs/99-delivery-selfcheck-reverify.md) 可离线用 `git show 9866c53:docs/99-delivery-selfcheck-reverify.md` 查看。
现在仅保留[一份正文](verification.md)，中文文件是入口。当前 **42 条单测、18 样本 0 差异**的复跑方法见 [README](../../README.md)。
