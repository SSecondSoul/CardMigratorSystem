# 源码传输和事件方法归属修复的全量结果

2026-11-26。修正Windows临时源码写入的换行损坏，并用导出父组件的AST可调用方法证明替代事件方法名文本搜索。全部70项冻结产物采用同一版本重新检查，保留未知模型结果和实际失败，不调用真实模型。目录中的20261126为本次运行启动日期。

## 通用修复

可信适配层用UTF-8字节写入临时Vue文件，避免已有CRLF被write_text扩展为CRCRLF、在内联模板中产生额外空行。上传原件不改，真正的额外模板空行仍保留；LF与CRLF的同一源码可得到相同的源定义匹配、诊断和修复候选。
事件方法存在性复用现有导出父组件AST元数据：普通／引号方法、函数属性、常量绑定函数均可识别；注释、字符串、方法调用、未导出的函数或子组件方法不能冒充父方法。重复、非可调用、被改写或未知归属继续失败。
没有新增生成路线，未改SSM＋模型策略、生成／修复Prompt、模型预算、候选门、质量阈值或已有失败；引擎来源清单保留原SHA及显式演进标签。

## 同版验证

- 298项、45模块关联回归通过。旧v14运行相同6个新增测试方法，记录15个失败条目（包括同一方法的多个子场景），异常0个。
- 独立目录真实AST、持久化LangGraph、API、前端、下载及浏览器验证通过，模型为明确记录响应测试替身；原数据库未更新。
- 当前冻结产物完整配置检查通过45/70；上一轮完整v9离线为43/70。真实v3新模型批次仍为15/70，首次混合配置仍12/70，不回写成当前离线结果。
- 相对各组件明确选择的已接受父版本，新通过：无。
- 已选参考通过项当前失败：无。
- 每项基线与候选均重新捕获浏览器；拒绝候选不替换有效父版本。无完整有效代码的未知模型结果不自动重试。

## 剩余问题

### ExpenseTracker

诊断：hidden_template_reactive_dependency、invalid_san_template_data_store_access、rendered_dom_mismatch、source_class_binding_not_landed、source_render_dependency_not_landed、watch_registration_not_in_lifecycle。编译／运行 pass。

### TodoList

诊断：rendered_control_state_mismatch、rendered_dom_mismatch。编译／运行 pass。

### FormRulePlayground

诊断：missing_prop_defaults、rendered_control_state_mismatch、rendered_dom_mismatch、template_structure_mismatch。编译／运行 pass。

### HabitWeekTracker

诊断：rendered_dom_mismatch。编译／运行 pass。

### ImageCropControls

诊断：rendered_dom_mismatch、source_dynamic_assignment_unproven、template_structure_mismatch。编译／运行 pass。

### KanbanColumnBoard

诊断：rendered_control_state_mismatch、rendered_dom_mismatch、template_structure_mismatch。编译／运行 pass。

### ShippingEstimator

诊断：source_dynamic_assignment_unproven。编译／运行 pass。

### MonitoringDashboard

诊断：dom_child_order_mismatch、invalid_san_event_handler_syntax、invalid_san_inline_style_object_binding、lifecycle_behavior_not_landed、missing_self_click_guard、missing_watch_migration、nested_state_mutation、rendered_control_state_mismatch、rendered_dom_mismatch、template_structure_mismatch、unsupported_san_inline_template_member_call。编译／运行 pass。

### TaskManager

状态：no_accepted_code_unknown_model_outcome_not_retried。未知模型结果未重试。

### AccessMatrix

诊断：rendered_control_position_mismatch、rendered_dom_mismatch。编译／运行 pass。

### AnalyticsDashboard

诊断：duplicate_class_attribute、invalid_san_computed_instance_method_call、missing_event_handlers、missing_init_data、missing_lifecycle_mapping、missing_prop_defaults、nested_state_mutation、rendered_dom_mismatch、unsupported_san_inline_template_math_global、watch_registration_not_in_lifecycle。编译／运行 pass。

### CapacityPlanningBoard

诊断：event_arguments_not_landed、missing_event_bindings、rendered_dom_mismatch、template_structure_mismatch。编译／运行 pass。

### ExperimentRolloutConsole

诊断：hidden_template_reactive_dependency、source_render_dependency_not_landed。编译／运行 pass。

### GradebookMatrix

诊断：rendered_control_position_mismatch、rendered_dom_mismatch、source_dynamic_assignment_unproven。编译／运行 pass。

### IncidentResponseBoard

诊断：rendered_dom_mismatch、source_dynamic_assignment_unproven。编译／运行 pass。

### InventoryBatchManager

诊断：missing_watch_migration、rendered_dom_mismatch、source_dynamic_assignment_unproven。编译／运行 pass。

### LocalizationWorkspace

诊断：dom_child_order_mismatch。编译／运行 pass。

### MediaReviewStudio

诊断：nested_state_mutation、rendered_dom_mismatch、source_class_binding_not_landed、source_dom_event_not_landed、template_structure_mismatch。编译／运行 pass。

### RuleBuilder

诊断：rendered_dom_mismatch。编译／运行 pass。

### SchemaMappingWorkbench

诊断：rendered_control_state_mismatch、rendered_dom_mismatch、target_browser_error。编译／运行 fail。

### SupportTicketConsole

诊断：source_dynamic_assignment_unproven。编译／运行 pass。

### TopologyEditor

诊断：dom_child_order_mismatch、lifecycle_behavior_not_landed、nested_state_mutation、rendered_control_position_mismatch、rendered_dom_mismatch、template_structure_mismatch、vue_this_state。编译／运行 pass。

### TripItineraryPlanner

诊断：nested_state_mutation、rendered_dom_mismatch、source_computed_collection_not_landed、source_filter_method_not_landed、source_record_update_not_landed、source_shared_record_projection_not_landed。编译／运行 pass。

### WarehousePickingWave

诊断：rendered_dom_mismatch、source_computed_option_not_landed。编译／运行 pass。

### WorkflowDiagramEditor

诊断：rendered_dom_mismatch。编译／运行 pass。

## 下一批实验前的工作

整体修复仍在进行；针对剩余实际业务丢失、初始化／watch／事件／共享记录与DOM差异继续分根因闭环，不以更宽阈值或反复试跑替代修复。固定最终版本并核验API／Worker指纹后，才新建下一批70项真实模型实验。
本轮没有调用真实模型、访问云数据库或重启用户服务；没有运行validation/test子集。报告和Notebook与原始结果、拒绝记录及历史版本分别保存。

## 证据入口

- ../composed_v15_full_replay_20261126/：全量原始重放、候选、截图及有效代码。
- 根目录migration_system/docs/verification/2026-11-26_full_v15/：旧版RED、同版回归和实现快照。
- 同级summary.json、results.json、remaining.json、standalone.json和analysis.ipynb。
