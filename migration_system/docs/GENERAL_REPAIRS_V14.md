# 父组件源码初始化恢复

2026-11-26。现有纯源初始化证明新增对已声明prop的`this.prop`残留识别。它不是有效San读取，也不直接放行：通过完整源工厂、纯getter、有序初始化及无副作用钩子的原证明后，整段初始化仍替换为`this.data.get/set`，并在computed求值前提供形状正确的临时数组。未知实例字段、调用副作用、原地变异和动态成员仍拒绝。

只修改`bounded_semantics.cjs`的一处资格检查及`MANIFEST.json`中的bundle SHA与演进标签。原source SHA保留，引擎仍99文件、88原件、2包装、8显式演进、1既有共享模块。生成／修复Prompt、预算、阈值、候选门和完整SSM＋模型路线不改。

当前5模块21项初始化与复用专项通过；相同4项新增用例在冻结v13上3失败、0异常。上一版288项完整关联回归是另一版本，不与本次相加，也不充当当前全量回归。当前独立副本的AST、持久化LangGraph、API、前端、下载和浏览器验证通过，真实模型调用0、原数据库未更新。

三项冻结产物重放中PlaybackQueue与PasswordStrengthMeter保持完整配置检查通过。TopologyEditor的`null.find`崩溃消除、编译／运行恢复通过；最小初始化候选被原候选门接受。源码初始化指纹证明将此前被崩溃遮蔽的控件路径差异识别为诊断细化，仍保留结构失败；生命周期、timer、嵌套写回和Vue式this残留尚未全部解决，没有改判整组件通过。

修改前的内存原型单独保留。它在尚未接入生产资格检查时，缺少对应的生产初始化指纹证明，候选被拒绝；该记录没有改写为后来的生产接受结果。

报告与已执行代码单元的Notebook在`experiment_runs/parent_initialization_v14_review_20261126/`。原始生产重放在`parent_initialization_v14_replay_20261126/`，修改前原型在`parent_initialization_v14_probe_20261126/`；专项及RED在`migration_system/docs/verification/2026-11-26_parent_initialization_v14/`。248个重放载荷、225个专项载荷、原型及历史引用哈希核验通过。

整体目标仍在进行：继续生命周期／timer、模板及事件、watch调度、共享记录写回与真实DOM／视觉差异，再做统一版本全量离线回归和下一批70项配置冻结。目前没有新的70项通过率或付费运行，不覆盖历史43/70离线、15/70真实模型及12/70首次混合配置的结果。
