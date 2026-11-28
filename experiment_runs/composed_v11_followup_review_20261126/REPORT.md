# 数组副本校验和子组件字面量绑定修复结果

2026-11-26核验汇总，保留原证据目录的20261120版本标签。六项冻结产物重放中2项通过，其中PlaybackQueue新增通过，PasswordStrengthMeter保持通过；其余4项失败。未重测其余64项，不推算新的70项通过率。

## 修复范围

数组校验区分复制容器与复制记录：只认可声明数组的局部副本、两次移动同一元素、立即写回同一字段的完整用途链。共享记录写入、逃逸、条件／提前／缺失写回、对象展开覆盖、重复字段及已知原生数组覆盖继续拒绝。该规则不改生成代码。
子组件字面量修复要求源码和目标的注册关系、Number／Boolean声明、字面值及完整祖先作用域匹配，将错误字符串参数恢复为San数据绑定。原生HTML、未知表达式、错值、类型捕获和未知循环不猜测转换。最小真实浏览器用例已通过，但实际MonitoringDashboard仍未匹配此规则，不能宣称其height问题已修复。
生成仍为完整SSM＋模型，无整组件规则生成、公开实例代理或组件名白名单。生成／修复Prompt、预算、阈值与候选门未改。

## 验证结果

- 当前实现275项、37模块同版关联回归通过。旧v10实现运行相同新增断言：11项，3失败、0异常。
- 独立目录系统运行验证通过，实际内部AST／持久化LangGraph／API／前端／下载／浏览器，模型为明确的记录响应替身；真实云模型调用0，原数据库未更新。
- 初始预检因数组形状证明需收紧而停止；其中一次旧版浏览器测试缺配置，出现基础设施异常。STOPPED、原日志和原实现均保留，不混入最终测试通过数。
- 历史v9完整离线43/70、真实v3模型15/70、首次混合配置12/70均不回写。代表性交互未配置时仍为not_run。

## 六项重放结果

### PlaybackQueue

配置检查通过。无新代码候选。
保留诊断：无。

### MonitoringDashboard

配置检查未通过。无新代码候选。
保留诊断：dom_child_order_mismatch、invalid_san_event_handler_syntax、invalid_san_init_data_store_access、invalid_san_inline_style_object_binding、lifecycle_behavior_not_landed、missing_inline_prop_dependent_initialization、missing_self_click_guard、missing_watch_migration、nested_state_mutation、rendered_control_state_mismatch、rendered_dom_mismatch、target_browser_error、template_structure_mismatch、unsupported_san_inline_template_math_global、unsupported_san_inline_template_member_call。

### TopologyEditor

配置检查未通过。无新代码候选。
保留诊断：dom_child_order_mismatch、lifecycle_behavior_not_landed、missing_prop_dependent_initialization、nested_state_mutation、rendered_control_state_mismatch、rendered_dom_mismatch、target_browser_error、template_structure_mismatch、vue_this_state。

### MediaReviewStudio

配置检查未通过。candidate_regression：拒绝并保留父版本。
保留诊断：nested_state_mutation、rendered_dom_mismatch、source_class_binding_not_landed、source_dom_event_not_landed、template_structure_mismatch。

### TripItineraryPlanner

配置检查未通过。无新代码候选。
保留诊断：nested_state_mutation、rendered_dom_mismatch、source_computed_collection_not_landed、source_filter_method_not_landed、source_record_update_not_landed、source_shared_record_projection_not_landed。

### PasswordStrengthMeter

配置检查通过。无新代码候选。
保留诊断：无。

## 后续问题

MonitoringDashboard的真实height字符串仍未命中注册图证明；先检查适用条件，不放松类型校验。TopologyEditor的父初始化、内联子组件初始化、watch和真正嵌套写回仍需后续修复。
MediaReviewStudio的候选新增missing_event_bindings，被普通回退门拒绝；拒绝候选不作有效父版本。TaskManager仍无完整有效产物，不自动重试。

引擎仍99文件：88份原件、2份既有包装、8份显式演进、1份既有新增共享证明模块。detached_record_semantics.cjs保留原source_sha256，新增演进标签；没有把修改后的规则伪装成未改复用。

## 证据入口

- ../composed_v11_followup_verified_replay_20261120/：六项原始截图、有效代码、候选、门禁和诊断。
- migration_system/docs/verification/2026-11-20_followup_v11_verified/：RED／GREEN、当前源码与测试快照。
- 同级summary.json、results.json、standalone.json、analysis.ipynb及SHA256SUMS.txt。
