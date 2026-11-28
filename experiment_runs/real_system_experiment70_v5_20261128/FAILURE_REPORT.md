# real_system_experiment70_v5_20261128 实验结果

状态：completed。已完成 70/70，通过 49，未通过 21，待运行 0。

仅统计本批新任务，不复用网页历史结果；未运行交互场景和人工验收。原始报告、候选、截图和收据保持不变。

## 失败归类与下一轮通用修复

以下按每种错误涉及的样本数统计，同一样本可以涉及多类错误，不等同于独立缺陷数。

- 结构或控件状态 / `rendered_dom_mismatch`：12 个样本（TodoList、FormRulePlayground、ImageCropControls、MonitoringDashboard、AccessMatrix、CapacityPlanningBoard、GradebookMatrix、IncidentResponseBoard、RuleBuilder、TopologyEditor、TripItineraryPlanner、WorkflowDiagramEditor）。
- 结构或控件状态 / `template_structure_mismatch`：4 个样本（FormRulePlayground、ImageCropControls、MonitoringDashboard、SchemaMappingWorkbench）。
- 其他待诊断 / `vue_this_state`：4 个样本（WorkoutPlanner、MonitoringDashboard、AccessMatrix、TopologyEditor）。
- 语法或编译运行 / `target_template_syntax_error`：3 个样本（ExpenseTracker、TaskManager、AnalyticsDashboard）。
- 结构或控件状态 / `rendered_control_state_mismatch`：3 个样本（TodoList、MonitoringDashboard、AccessMatrix）。
- 其他待诊断 / `source_dynamic_assignment_unproven`：3 个样本（ImageCropControls、GradebookMatrix、InventoryBatchManager）。
- 静态语义或响应式 / `nested_state_mutation`：3 个样本（MilestoneTimeline、MonitoringDashboard、TripItineraryPlanner）。
- 结构或控件状态 / `invalid_san_template_data_store_access`：2 个样本（MilestoneTimeline、WorkoutPlanner）。
- 静态语义或响应式 / `missing_prop_dependent_initialization`：2 个样本（WorkoutPlanner、AccessMatrix）。
- 静态语义或响应式 / `hidden_template_reactive_dependency`：2 个样本（MonitoringDashboard、InventoryBatchManager）。
- 语法或编译运行 / `target_browser_error`：2 个样本（MonitoringDashboard、AccessMatrix）。
- 语法或编译运行 / `target_sfc_syntax_error`：1 个样本（ExpenseTracker）。
- 结构或控件状态 / `rendered_control_position_mismatch`：1 个样本（FormRulePlayground）。
- 结构或控件状态 / `dom_child_order_mismatch`：1 个样本（MonitoringDashboard）。
- 静态语义或响应式 / `invalid_component_prop_two_way_binding`：1 个样本（MonitoringDashboard）。
- 静态语义或响应式 / `invalid_dynamic_attribute_binding`：1 个样本（MonitoringDashboard）。
- 静态语义或响应式 / `invalid_san_computed_direct_access`：1 个样本（MonitoringDashboard）。
- 静态语义或响应式 / `invalid_san_computed_instance_method_call`：1 个样本（MonitoringDashboard）。
- 语法或编译运行 / `invalid_san_event_handler_syntax`：1 个样本（MonitoringDashboard）。
- 其他待诊断 / `missing_self_click_guard`：1 个样本（MonitoringDashboard）。
- 其他待诊断 / `missing_watch_migration`：1 个样本（MonitoringDashboard）。
- 结构或控件状态 / `unsupported_san_inline_template_member_call`：1 个样本（MonitoringDashboard）。
- 静态语义或响应式 / `vue_methods_wrapper`：1 个样本（MonitoringDashboard）。
- 视觉或样式 / `san_style_scoped`：1 个样本（AccessMatrix）。
- 静态语义或响应式 / `event_arguments_not_landed`：1 个样本（CapacityPlanningBoard）。
- 静态语义或响应式 / `missing_event_bindings`：1 个样本（CapacityPlanningBoard）。
- 其他待诊断 / `source_render_dependency_not_landed`：1 个样本（ExperimentRolloutConsole）。
- 静态语义或响应式 / `source_class_binding_not_landed`：1 个样本（MediaReviewStudio）。
- 静态语义或响应式 / `lifecycle_behavior_not_landed`：1 个样本（TopologyEditor）。
- 静态语义或响应式 / `source_filter_method_not_landed`：1 个样本（TripItineraryPlanner）。
- 其他待诊断 / `source_record_update_not_landed`：1 个样本（TripItineraryPlanner）。
- 其他待诊断 / `source_shared_record_projection_not_landed`：1 个样本（TripItineraryPlanner）。

整批完成前不修改迁移实现。完成后逐组检查源 Vue、初始 San、各修复候选和评估证据，区分迁移缺陷、评估误报和环境问题；先用冻结失败产物验证通用修复，再建立 v2 批次回归，不覆盖本批结果。
