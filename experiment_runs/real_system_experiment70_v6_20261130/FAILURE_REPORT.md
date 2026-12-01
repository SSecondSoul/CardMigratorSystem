# real_system_experiment70_v6_20261130 实验结果

状态：paused。已完成 62/70，通过 47，未通过 15，待运行 8。

仅统计本批新任务，不复用网页历史结果；未运行交互场景和人工验收。原始报告、候选、截图和收据保持不变。

## 失败归类与下一轮通用修复

以下按每种错误涉及的样本数统计，同一样本可以涉及多类错误，不等同于独立缺陷数。

- 结构或控件状态 / `rendered_dom_mismatch`：5 个样本（NotificationCard、ImageCropControls、MeetingPollScheduler、CapacityPlanningBoard、CrisisCommunicationHub）。
- 语法或编译运行 / `target_script_syntax_error`：4 个样本（MonitoringDashboard、TaskManager、GradebookMatrix、LocalizationWorkspace）。
- 其他待诊断 / `source_dynamic_assignment_unproven`：2 个样本（ImageCropControls、InventoryBatchManager）。
- 结构或控件状态 / `template_structure_mismatch`：2 个样本（ImageCropControls、CapacityPlanningBoard）。
- 结构或控件状态 / `invalid_san_template_data_store_access`：2 个样本（MilestoneTimeline、WorkoutPlanner）。
- 静态语义或响应式 / `missing_prop_defaults`：1 个样本（NotificationCard）。
- 静态语义或响应式 / `source_class_binding_not_landed`：1 个样本（ExpenseTracker）。
- 静态语义或响应式 / `invalid_s_for_key_binding`：1 个样本（MeetingPollScheduler）。
- 静态语义或响应式 / `nested_state_mutation`：1 个样本（MilestoneTimeline）。
- 静态语义或响应式 / `missing_prop_dependent_initialization`：1 个样本（WorkoutPlanner）。
- 其他待诊断 / `vue_this_state`：1 个样本（WorkoutPlanner）。
- 语法或编译运行 / `target_template_syntax_error`：1 个样本（TaskManager）。
- 语法或编译运行 / `target_sfc_syntax_error`：1 个样本（AnalyticsDashboard）。
- 静态语义或响应式 / `hidden_template_reactive_dependency`：1 个样本（CapacityPlanningBoard）。
- 其他待诊断 / `source_render_dependency_not_landed`：1 个样本（ExperimentRolloutConsole）。
- 其他待诊断 / `missing_watch_migration`：1 个样本（InventoryBatchManager）。

整批完成前不修改迁移实现。完成后逐组检查源 Vue、初始 San、各修复候选和评估证据，区分迁移缺陷、评估误报和环境问题；先用冻结失败产物验证通用修复，再建立 v2 批次回归，不覆盖本批结果。
