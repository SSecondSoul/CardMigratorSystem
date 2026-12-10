# real_system_experiment70_v7_20261209 实验结果

状态：completed。已完成 70/70，通过 50，未通过 20，待运行 0。

仅统计本批新任务，不复用网页历史结果；未运行交互场景和人工验收。原始报告、候选、截图和收据保持不变。

## 失败归类与下一轮通用修复

以下按每种错误涉及的样本数统计，同一样本可以涉及多类错误，不等同于独立缺陷数。

- 结构或控件状态 / `rendered_dom_mismatch`：11 个样本（NotificationCard、SortCycleButton、ThemePreviewToggle、TodoList、QuizNavigator、ShippingEstimator、AccessMatrix、AnalyticsDashboard、ForecastSimulator、InventoryBatchManager、TopologyEditor）。
- 结构或控件状态 / `rendered_control_state_mismatch`：5 个样本（TodoList、QuizNavigator、AccessMatrix、ForecastSimulator、TopologyEditor）。
- 静态语义或响应式 / `nested_state_mutation`：4 个样本（TodoList、TaskManager、TopologyEditor、TripItineraryPlanner）。
- 语法或编译运行 / `target_browser_error`：3 个样本（QuizNavigator、AccessMatrix、TopologyEditor）。
- 结构或控件状态 / `dom_child_order_mismatch`：3 个样本（ShippingEstimator、InventoryBatchManager、TopologyEditor）。
- 结构或控件状态 / `template_structure_mismatch`：3 个样本（AnalyticsDashboard、LocalizationWorkspace、TopologyEditor）。
- 静态语义或响应式 / `source_class_binding_not_landed`：2 个样本（NotificationCard、MediaReviewStudio）。
- 结构或控件状态 / `rendered_control_position_mismatch`：2 个样本（AnalyticsDashboard、SupportTicketConsole）。
- 静态语义或响应式 / `event_arguments_not_landed`：2 个样本（CapacityPlanningBoard、LocalizationWorkspace）。
- 静态语义或响应式 / `missing_event_bindings`：2 个样本（CapacityPlanningBoard、LocalizationWorkspace）。
- 其他待诊断 / `vue_this_state`：2 个样本（ForecastSimulator、TopologyEditor）。
- 其他待诊断 / `source_dynamic_assignment_unproven`：2 个样本（GradebookMatrix、IncidentResponseBoard）。
- 其他待诊断 / `invalid_san_directive_interpolation`：1 个样本（NotificationCard）。
- 静态语义或响应式 / `missing_prop_defaults`：1 个样本（NotificationCard）。
- 静态语义或响应式 / `source_literal_binding_analysis_unavailable`：1 个样本（NotificationCard）。
- 其他待诊断 / `source_literal_range_analysis_unavailable`：1 个样本（NotificationCard）。
- 静态语义或响应式 / `invalid_component_prop_two_way_binding`：1 个样本（TodoList）。
- 静态语义或响应式 / `invalid_san_computed_namespace_access`：1 个样本（QuizNavigator）。
- 语法或编译运行 / `target_script_syntax_error`：1 个样本（MonitoringDashboard）。
- 静态语义或响应式 / `invalid_san_inline_event_payload`：1 个样本（TaskManager）。
- 其他待诊断 / `missing_watch_migration`：1 个样本（TaskManager）。
- 其他待诊断 / `source_parent_watch_exception_policy_unproven`：1 个样本（TaskManager）。
- 其他待诊断 / `source_parent_watch_not_landed`：1 个样本（TaskManager）。
- 静态语义或响应式 / `source_method_interface_not_landed`：1 个样本（InventoryBatchManager）。
- 结构或控件状态 / `unbalanced_template_interpolation`：1 个样本（InventoryBatchManager）。
- 静态语义或响应式 / `lifecycle_behavior_not_landed`：1 个样本（TopologyEditor）。
- 静态语义或响应式 / `missing_prop_dependent_initialization`：1 个样本（TopologyEditor）。
- 静态语义或响应式 / `source_computed_collection_not_landed`：1 个样本（TripItineraryPlanner）。

整批完成前不修改迁移实现。完成后逐组检查源 Vue、初始 San、各修复候选和评估证据，区分迁移缺陷、评估误报和环境问题；先用冻结失败产物验证通用修复，再建立 v2 批次回归，不覆盖本批结果。
