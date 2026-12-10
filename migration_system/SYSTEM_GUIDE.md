# 安装与运行

2026-12-01 最新：[执行中数据库故障处理](docs/EXECUTION_DATABASE_RECOVERY_V3.md) 已完成，16 模块、256 项关联测试及云库零命中 UPDATE 验证通过。真实实验保留 66/70 项已收集、50 项通过；hb2 补充批次在第 5 项 `topology_editor` 执行中因连接超时暂停，旧任务、3 次已返回调用及断点已冻结，尚有 3 项未提交。新代码指纹已变化，先审核独立升级续跑记录，不直接用新版 Worker 执行旧 running 任务，不修改旧协议或重发未知调用。此前 [轮询修复的 261 项验证](docs/WORKER_POLL_RECOVERY_V2.md) 和 [心跳修复的 531 项验证](docs/HEARTBEAT_RECOVERY_V1.md) 保留为各自版本证据。

2026-11-30 本轮通用修复已完成离线准入核验，详见 [真实 v5 问题的通用修复进展](docs/GENERAL_REPAIRS_V18.md)。最终同版的 81 模块 468 项完整回归、124/124 份历史产物保护及仓库外独立运行通过；70 项冻结回放为 55/70，原真实通过的 49 项无回退。生成／修复共享 Prompt 为 v10，原预算和阈值不变，不修改源 Vue 或既有产物。独立运行使用明确的模型响应替身，不是模型通过率。真实 v5 保留 49/70，已经完成；真实 v6 批次 `real_system_experiment70_v6_20261130` 已通过准入核验并启动，当前进度见 [实时汇总](../experiment_runs/real_system_experiment70_v6_20261130/summary.json)。本轮曾因 MySQL 锁释放异常停止，原第五项完成后补收结果，用户重启匹配 Worker 后从第六项恢复；已完成任务未重跑，不重复启动 v5 或重发旧未知调用。

2026-11-28 v17 完成记录：已基于真实 v4 全部 70 项的问题清单实施本轮通用修复，60 模块 375 项测试及仓库外独立运行通过。冻结旧产物离线回放为 50/70、无原通过项回退；后续真实 v5 已收齐 70 项，49 通过（70.00%），相对真实 v4 的 48 项净增 1 项，但有 2 项回退，仍有 20 项预算耗尽、1 项响应未知。详见 [v17 修复与边界](docs/GENERAL_REPAIRS_V17.md)、[真实 v5 结果](docs/REAL_EXPERIMENT_V5_20261128.md) 和仓库根目录 `experiment_runs/analysis_real_v5_vs_v4_20261128/analysis.ipynb`。本轮完成不代表全部问题解决；不要重复准备或启动 `real_system_experiment70_v5_20261128`，也不要恢复旧未知调用。后续修改和复跑另立版本。

2026-11-27：本轮通用修复与验证见 [v16记录](docs/GENERAL_REPAIRS_V16.md)。313项关联回归及独立运行通过；旧产物46/70离线通过，与新模型结果分开。真实v4批次已完成70项收集，48项通过（68.57%），相对同源v3的15/70净增33项；仍有19项修复预算耗尽、2项运行异常、1项模型结果未知。详见 [真实实验结果](docs/REAL_EXPERIMENT_V4_20261127.md) 和仓库根目录 `experiment_runs/analysis_real_v4_vs_v3_20261127/analysis.ipynb`。不要重复启动已完成批次或恢复未知调用；后续修改需另立版本，历史结果保留。

2026-11-19：已开始依据 70 个组件的全部问题类别实施通用修复，覆盖属性级语法定位、压缩代码方法展开、内部调用契约、class 表示证明、浏览器容量／被动内嵌资源，以及生成与修复共享约束。过程和最终验证见 [通用修复 v3](docs/GENERAL_REPAIRS_V3.md)。历史结果保留；不降低质量阈值，不启用整体规则生成，不把离线重放当作真实新生成通过率。更新后 API／Worker 需按当前云库配置重启，新建任务使用新指纹。

云数据库已完成 34 表／版本、专用账号／加密凭据及新管理员 `admin`；API 已使用云库配置在 127.0.0.1:8790 启动。真实原生数据库、HTTP／匿名鉴权及 Worker 一次空闲检查通过；常驻 Worker、实际登录和模型迁移／下载仍需按 [云库启用指南](docs/deployment/MYSQL_CLOUD_ACTIVATION.md) 当前步骤验证。旧 SQLite 不迁移、不覆盖，不重复建表或创建账号，不使用 root 运行 API／Worker。

远端数据库已建表后，按 [MySQL 连接准备](docs/deployment/MYSQL_CONNECTION_PREPARATION.md) 配置专用账号、网络与 TLS，并使用独立只读检查工具。本阶段不切换 API／Worker，不迁移 SQLite 数据；实际 8.0.41 与交接目标 8.4 的差异单独保留。

**2026-11-18 SQLite 多用户版已实现。现在要用账号登录／用户管理，请直接按 [多用户启动指南](MULTI_USER_GUIDE.md) 操作**：使用 `--config configs/multi_user.toml` 初始化独立库、隐藏密码提示创建首个管理员，再以同一配置启动 API 和迁移 Worker。下面未带该参数的命令仍是原本机单用户实验模式，不要混用两个模式的 API／Worker。

远程 MySQL 准备使用 [完整 34 表交接 v2](docs/deployment/mysql_handoff_v2/MYSQL_MULTI_USER_HANDOFF.md)，与当前 SQLite 0008 实现对齐；这一份 Markdown 已包含所有字段、关系、建库／核验 SQL、权限和回报模板，可以单独交给另一台 AI，不依赖 v1。原 [v1 交接](docs/deployment/mysql_handoff_v1/MYSQL_DATABASE_HANDOFF.md) 仅保留为历史。独立连接工具及其附加驱动已准备；当前尚未登录远端 MySQL 或迁移原库，业务运行仍需后续完成连接配置、事务、初始化与备份适配。

最新增量（2026-11-18 闭环 v2）：修正普通对象键／简写比较误报，补齐 `this.computed.*` 的 AST 检测与有界修复，并用控件身份／父拓扑证据区分候选诊断细化与新缺陷。沿用 v4 范围，生成仍走模型，历史失败不改判；五次冻结重放仍有真实或未获准归一化的结构差异，不能宣称全部通过。见 [结果与边界](docs/CLOSED_LOOP_V2.md)。

当前更新（2026-11-18）：新任务范围为 `san-supported-migration-v4`，继续使用模型生成、校验和有界修复，不启用源 AST 确定性生成。按用户确认，动态 setter 仅证明“源码内部可静态确认的普通 data 状态键调用”，不证明任意外部公开键等价；不按方法名放行，也不修改 Vue 源码。历史任务和证据不改判。详见 [通用修复与边界](docs/SEMANTIC_COMPARISON_V1.md)。

当前使用[有明确支持范围的生产闭环](docs/PRODUCTION_CLOSURE_V1.md)，不启用公开实例代理研究。先完成一条范围内真实任务即可，不必先配置 LoRA／LangSmith／CLIP，也不必等待完整兼容契约。旧任务仍按原指纹保留，新实现请创建新任务。

所有命令均在 **`migration_system` 目录内**执行，不需要原“毕业设计”根目录的代码或 Node 依赖。需要 Python、Node.js 和本机 Chromium／Edge／Chrome；当前验证环境是 Windows，其他平台须单独复测。

## FastAPI 接口升级（2026-12-10）

HTTP 层已改为 FastAPI／Uvicorn；接口地址、JSON／错误码、Cookie／CSRF、用户隔离和下载方式保持兼容。生成／修复 Prompt、迁移评估、数据库表和独立 Worker 不在本次修改范围。保留 Werkzeug 仅用于已有账号的密码哈希校验，不再用于 HTTP 服务；没有把 Flask 挂载到 FastAPI。

验证：203 项接口／本机浏览器回归、40 项前端测试及 TypeScript 检查通过，未调用付费模型或修改云库。41 个接口的 URL／请求方法逐项一致，迁移与业务相关 256 个文件相对 v7 冻结版未变。详见 [验证收据](docs/verification/2026-12-10_fastapi_v1/report.json)。

升级依赖后停止旧 API，再执行原 `serve` 命令即可。使用云库时，在本目录执行：

```powershell
uv pip install --python .venv/Scripts/python.exe --require-hashes -r requirements.lock -r requirements-mysql.lock
& .venv/Scripts/python.exe scripts/run_system.py serve --config configs/mysql_multi_user.local.toml
```

不要重新初始化云库或管理员。默认本机模式不带 `--config`；公网 ASGI 工厂和反向代理约束见 [多用户指南](MULTI_USER_GUIDE.md)。本次不自动关闭或重启正在运行的服务。实现／依赖指纹更新后，新建迁移任务前应重启旧 Worker；历史任务不改绑定、不自动重发。

接口离线复测（每次指定新的输出目录，避免覆盖证据）：

```powershell
& .venv/Scripts/python.exe scripts/verify_fastapi.py --output var/verification/fastapi_recheck_01
```

该脚本使用临时 SQLite 和原生 ASGI／浏览器测试，阻止 Python 连接外网，不提交付费迁移；结果保存为 `report.json`、`test.log` 和包含源码／测试哈希的 `protocol.json`。接口测试通过不表示此前组件迁移缺陷已修复，也不等于公网部署安全验收。

## 1. 安装（已有对应依赖时可跳过）

```powershell
cd 你的路径\migration_system
uv venv .venv
uv pip sync --python .venv/Scripts/python.exe --require-hashes requirements.lock
npm.cmd --prefix engine ci
npm.cmd --prefix browser ci
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

保留三份 Node 锁是为了不升级原来不同模块已验证的版本。`engine` 包含 AST／San 依赖，`browser` 包含 Puppeteer／像素依赖，`frontend` 包含 Vue 及构建工具；都是本目录内部，不依赖父目录 node_modules。不需要启动旧 `local_server`。

只读检查：

```powershell
& .venv/Scripts/python.exe scripts/run_system.py check
```

它核验内部实现指纹和目录配置，不调用模型，也不初始化数据库。`scaffold_verified` 不等于组件迁移通过。

## 2. 配置与新数据库

模型／浏览器／追踪／LoRA 统一在 `configs/system.toml`；现有用户配置未被本轮重构改写。模型密钥放在其 `api_key_env` 指定的环境变量中，不写入源码。LangSmith 上传默认仍需显式开关与凭据，不在重构验证中自动启用。

默认运行路径在 `configs/development.toml`：

- 数据库与图检查点：`var/runtime/`。
- 上传源文件、SSM、San、报告、截图和调用收据：`var/artifacts/`。

原 `var/business.sqlite3`／`var/langgraph.sqlite3` 及原仓库 `data/experiments/migration_system/` 保留不动。它们不是新路径中的空记录，也没有被删除；不自动导入、不改旧任务实现绑定、不自动重发旧模型请求。本轮只在临时副本初始化测试库，未替你初始化实际新库。

停止本系统旧 API／Worker 后，在本目录显式初始化新的默认路径：

```powershell
& .venv/Scripts/python.exe scripts/run_system.py init-db
```

## 3. 启动（两个终端）

终端一：

```powershell
& .venv/Scripts/python.exe scripts/run_system.py serve
```

终端二，同样进入本目录：

```powershell
$env:LLM_API_KEY = '你的模型密钥'
& .venv/Scripts/python.exe scripts/run_system.py migration-worker
```

如果配置中的密钥变量名不是 LLM_API_KEY，使用配置指定的变量名。打开 http://127.0.0.1:8790/；用户页面自动建立本地会话，不再需要填写写入令牌。会话有效期 8 小时，API 重启后失效；刷新页面可自动连接，失败的写入请求不会自动重发。此模式仅适用于本机单用户，不是公网账号认证。`worker` 现在也是真实迁移 Worker 的别名；仅演练旧开发夹具时才使用 `development-worker`。

实验脚本／旧开发夹具仍可使用 `X-Cardmig-Token`。如需此接口，在启动 API 前设置 `$env:CARDMIG_SYSTEM_WRITE_TOKEN = [guid]::NewGuid().ToString('N')` 并仅在自己的终端使用；未设置时 API 自动生成内部随机令牌，不暴露给页面。模型 API Key 仍只提供给 Worker。会话与安全边界见 [本地浏览器会话](docs/LOCAL_BROWSER_SESSION_V1.md)。

上传可信 Vue 源码后点击创建任务；页面保留源码执行及模型费用说明，不再要求额外确认勾选。提交仍保存后台确认字段，便于实验分析；上传或建立会话不会自动创建任务。源语法／支持范围问题在模型前阻断；模型调用后保存每次实际响应／用量，候选复测后才能接受。下载和人工反馈不能覆盖自动结论。Ctrl+C 停止服务，不删除数据库。

## 4. 提交现有组件：原有模型迁移流程

停止旧 API／Worker 后按第 3 节重启，浏览器 Ctrl+F5 刷新。页面范围应为 `san-supported-migration-v4`；否则仍是旧服务或旧页面。

上传你原来的 Vue 源码，**不要修改 setValue，也不要用已知正确的 San 作为输入**。用户页面固定“SSM ＋ 有界修复”，填写后创建新任务，无需选择基线／消融策略或输入本地令牌。不需要指定特殊组件名称、规则路径或专用 JSON。原有 SSM 生成 Prompt、静态校验、模型修复 Prompt、候选复测和回退继续使用。

评估配置中的交互 JSON 是**可选测试用例**，不是生成参数或路由条件。不填时仍进行静态、编译运行、初始结构和视觉检查，交互项标记 `not_run`，不宣称完整功能通过。[capacity-planning-actions.json](configs/diagnostics/capacity-planning-actions.json) 仅是 CapacityPlanningBoard 的可选验收示例，其他组件无需使用它。

新任务成功进入生成阶段后，应有模型调用收据；初始来源为 `generation`，后续修复来源仍按实际模型修复或原有规则修复记录。源码中的动态赋值不再被单独提前拒绝，但错误生成仍会被校验并尝试有界修复，预算用尽仍如实失败。语法错误、外部依赖等原有限制仍保留；不保证任意公开 API 全部等价。

本轮同时修正动态 class 固定 token 在源／目标模板上的不对称比较，并区分真实 DOM 结构、class 表示差异和控件路径变化。原始 DOM／TED 始终保留；仅在现有保守观察审查获准时归一化 class 空属性、HTML 空白、顺序及重复 token。未知依赖不忽略差异，新增包装节点不按“表示差异”删除。逐方法证明在报告 `assessment.source_method_contracts`，被拒原因也会进入修复输入；保留 helper 与源码匹配的内联写入均可证明，单纯同名或键名相同不能通过。

2026-11-18 修复输入整理：生成阶段仍发送原有完整语义信息。随后生成输入 v2 仅去掉完整 SSM JSON 的缩进，不删除字段、方法体或默认值，原生成规则保持不变；模型每次输出上限由 8192 改为 32768。详见 [生成输入与输出预算 v2](docs/GENERATION_CONTEXT_V2.md)，新配置不能混入旧冻结批次。模型修复不再追加整份 `evaluation`；重复诊断合并，样式差异按属性计数并保留路径／源值／目标值示例，已截断的观察明确标记。已识别错误只发送相关 SSM 分区；未知错误保守回退完整 SSM 的紧凑 JSON，不截断方法体或默认值。原有语义契约和未修改代码仍需保留，不能把未发送的字段理解为源中不存在。

完整 SSM、评估、原始浏览器数据仍本地保存；规则修复读取完整证据，质量门和候选回退不变。每次语义模型修复新增 `calls/<轮次>/repair-context.json`，记录证据哈希、选择范围、原始／发送字符数；实际发送内容和提供方 Tokens 仍以 `request.json`／`receipt.json` 为准。字符减少不等于相同幅度的 Token 或费用减少。重启 API／Worker、创建新任务使用此策略，不恢复旧实现检查点；不会自动重发旧调用或提高额度。

旧任务 `dc9c942c547745ed989bc3db583af744` 来自现已撤销的规则路径，不恢复、不改写为模型结果。需要比较当前效果时创建新任务；不要跨实现版本继续旧检查点。

## 5. 可选：普通模型路径冒烟 CounterCard

这是工程冒烟任务，不是独立论文测试样本；请创建新任务，不恢复旧版本检查点。页面上传或粘贴以下源码，文件名填 `CounterCard.vue`，使用默认 SSM 策略和修复预算：

```vue
<template><button class="card" @click="increment">{{ count }}</button></template>
<script>
export default {
  name: 'CounterCard',
  data() { return { count: 0 } },
  methods: { increment() { this.count++ } }
}
</script>
<style>.card { color: rgb(20, 40, 60); }</style>
```

在“评估配置”的交互 JSON 填：

```json
[{"name":"increment","type":"click","selector":"button"}]
```

阅读源码执行及模型费用说明后点击创建，无需填写本地写入令牌。验收查看：新任务范围以页面当前支持范围为准；模型调用／Tokens 有真实收据；六个质量维度（含交互）通过；SSM、San、报告能下载；人工确认另外记录。初始产物已通过时不应为演示强制修复；如失败，按该任务实际诊断处理，不放宽门槛或反复付费复跑。

历史报告中的 `source_dynamic_key_contract_unsupported` 保留原结论；当前生产预检查不再仅因该模式停止，其他解析／配置阻断仍正常报告。

## 6. 验证与研究入口

```powershell
& .venv/Scripts/python.exe -m unittest discover -s tests -p 'test_*.py' -v
npm.cmd --prefix frontend test
& .venv/Scripts/python.exe scripts/verify_standalone.py --output var/refactor-verification/另选全新结果.json
```

最后一条把系统及已安装依赖实际复制到仓库外临时目录，禁止读取原工程源码，使用临时数据库、真实解析器／LangGraph／Puppeteer和明确的模型响应测试替代检查主链。不会调用真实模型或修改原库；需要浏览器启动权限。Python 已安装的第三方环境与本机浏览器仍是正常运行依赖，不属于旧项目源码。

`test_refactor_reuse.py` 是在原实验仓库运行的来源对照，独立复制后不存在旧源码时明确跳过；这不影响独立主链，也不把跳过当作获得新来源证据。历史冻结样本用例同样属于实验区对照，不宣称所有含旧数据的测试都能在新机器上凭空复现。

训练研究命令仍通过 `run_system.py build-training-data`、`train-lora` 进入；不在普通迁移时自动训练或下载模型。真实模型效果、LangSmith 上传及 LoRA 训练结果须用各自原始证据验证，不能用工程夹具通过替代论文统计。
