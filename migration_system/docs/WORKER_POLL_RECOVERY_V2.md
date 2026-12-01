# 迁移 Worker 只读轮询恢复

后续状态：hb2 剩余 8 项已实际启动并收集 4 项，3 项通过。第 5 项 `topology_editor` 执行中发生数据库连接超时，另作 [执行中故障处理](EXECUTION_DATABASE_RECOVERY_V3.md)。本页保留当时的轮询验证记录；当前新实现不能直接恢复本页的旧指纹协议。

2026 年 12 月 1 日的最新退出发生在主线程查询待执行任务时：PyMySQL 读取超时产生 MySQL 2013，随后事务清理抛出 `mysql_transaction_lock_release_failed`，覆盖了原始错误。该次不是上一版的心跳抢业务锁失败。

## 修复范围

- `workers/migration.py`：轮询只查询任务 ID，不读取整行 request／state JSON，也不申请业务全局锁。只有该只读查询的断线错误可以重新查询；连续 3 次失败即退出，单次执行模式不重试。每次尝试仍检查停止信号和心跳，执行任务前保留原进程互斥与健康检查。
- `persistence/database.py`：业务事务仍使用原全局锁。获取锁时结果未知会丢弃连接；执行或提交已失败时，清理失败不再覆盖原异常。连接已失效时不借新会话释放旧会话的锁。成功提交后若释放锁失败，仍报告失败，不伪装成功。
- 业务写入、额度扣减、模型调用和未知响应均不自动重试。生成／修复 Prompt、迁移规则、SSM、质量阈值和预算没有改变。

该修复降低轮询负载并处理短暂断线，不承诺网络或云数据库长期故障时 Worker 永不停止。日志没有足够信息判断本次读取超时源于网络、服务端负载还是其他因素。

## 验证结果

本版 17 个模块、261 项关联测试最终通过，其中新增 21 项覆盖断线分类、有限重查、心跳失效阻止执行、原异常保留、提交结果未知与业务／模型调用不重放。首次回归发现数据库交接文件仍保存旧心跳代码指纹，两条文档同步断言失败；只更新该指纹后，原 9 项交接测试复验通过。首次失败与复验记录均保留，建表 SQL 未改。

同版云库测试在独立会话和随机命名测试锁中触发真实读取超时：约 10.032 秒后保留驱动错误码 2013，失效连接未被用于重新释放锁，随后新连接的任务 ID 查询成功。测试锁已释放，模型调用数未变，任务、额度及表结构没有修改。

证据位于 [关联回归与云库验证](verification/2026-12-01_worker_poll_recovery_v2/)。本版验证范围为上述关联模块；上一版 [531 项完整回归](verification/2026-12-01_heartbeat_recovery_v1/regression/test-results.json) 仍属于心跳修复版，不能冒称为本版完整重跑结果。

## 原结果与剩余任务

原 v6 保留 62 项已收集结果：47 项通过、14 项未通过、1 项待复核。`localization_workspace` 的未知调用不重发、不改判。已封存但从未提交的 hb1 补充批次保留，不修改旧协议绕过版本检查。

剩余 8 项使用 `real_system_experiment70_v6_remaining8_hb2_20261201` 单独准备，保持原源码、预算、阈值及示例排除策略。准备只封存文件，不提交任务或调用模型；Notebook 的本地证据核对单元实际执行。后续按源组件关联覆盖情况、按版本分别报告，不能混称为同一冻结实现完整完成 70 项。

## 启动新版 Worker

在仓库根目录、已经设置模型密钥的 PowerShell 执行；若存在旧 Worker，先在旧终端按 Ctrl+C。

```powershell
& migration_system/.venv/Scripts/python.exe experiment_runs/run_worker_diagnostic.py --execute
```

本版 Worker 指纹为 `be99daa33165cd0d712124568a8a3742b73199e4ba3024240bb4fefbcd065e58`。启动后仍需核对在线指纹与验证范围，再提交剩余 8 项；不要执行 hb1 批次或恢复旧未知调用。

断线事务不能透明续接的原因见 [SQLAlchemy 连接故障说明](https://docs.sqlalchemy.org/en/14/faq/connections.html)。MySQL 命名锁属于取得它的会话，参见 [MySQL 锁函数说明](https://dev.mysql.com/doc/refman/8.0/en/locking-functions.html)。
