# real_system_experiment70_v6_remaining3_db3_20261201 实验结果

状态：completed。已完成 3/3，通过 1，未通过 2，待运行 0。

仅统计本批新任务，不复用网页历史结果；未运行交互场景和人工验收。原始报告、候选、截图和收据保持不变。

## 失败归类与下一轮通用修复

以下按每种错误涉及的样本数统计，同一样本可以涉及多类错误，不等同于独立缺陷数。

- 静态语义或响应式 / `hidden_template_reactive_dependency`：1 个样本（TripItineraryPlanner）。
- 静态语义或响应式 / `nested_state_mutation`：1 个样本（TripItineraryPlanner）。
- 静态语义或响应式 / `source_filter_method_not_landed`：1 个样本（TripItineraryPlanner）。
- 其他待诊断 / `source_record_update_not_landed`：1 个样本（TripItineraryPlanner）。
- 其他待诊断 / `source_shared_record_projection_not_landed`：1 个样本（TripItineraryPlanner）。
- 语法或编译运行 / `target_script_syntax_error`：1 个样本（WarehousePickingWave）。

整批完成前不修改迁移实现。完成后逐组检查源 Vue、初始 San、各修复候选和评估证据，区分迁移缺陷、评估误报和环境问题；先用冻结失败产物验证通用修复，再建立 v2 批次回归，不覆盖本批结果。
