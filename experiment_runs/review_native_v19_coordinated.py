"""Seal the coordinated native checkpoint and execute its Notebook cells."""
import ast
import contextlib
import io
import json
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding


def main():
    output=RUNS/'native_v19_coordinated_review_20261129'
    if output.exists():
        raise ValueError('immutable_output_required')
    core=binding()
    evidence={
        'focused':RUNS/'native_v19_current_20261129/summary.json',
        'selected':RUNS/'v5_native_coordinated_v19_replay_20261129/summary.json',
        'selected_protocol':RUNS/'v5_native_coordinated_v19_replay_20261129/protocol.json',
        'partial':PROJECT/'docs/verification/2026-11-29_full_v19_native/interrupted.json',
        'checked_red':RUNS/'native_checked_v19_20261129/red/result.json',
        'ownership_red':RUNS/'native_ownership_v19_20261129/red/result.json',
        'capture_red':RUNS/'native_computed_capture_v19_20261129/red/result.json',
        'real_v5':RUNS/'real_system_experiment70_v5_20261128/summary.json',
        'full_protocol':PROJECT/'docs/verification/2026-11-29_full_v19_coordinated/protocol.json',
        'all70_protocol':RUNS/'v5_parents_v19_coordinated_full_replay_20261129/protocol.json',
    }
    for name in ('focused','selected_protocol','full_protocol','all70_protocol'):
        if read(evidence[name])['implementation_sha256']!=core:
            raise ValueError('same_core_checkpoint_required')
    for name,path in evidence.items():
        write_once(output/'inputs'/(name+'.json'),read(path))
    write_once(output/'input_sha256.json',{p.relative_to(ROOT).as_posix():hashed(p) for p in evidence.values()})
    sections=[
        ('markdown','# 原生保真修复的协调验证\n\n当前实现补齐原生 checked／默认状态反映、只读 computed 的 class 证明，以及循环归属边界。生成与修复共用 Prompt v10，保留完整 SSM＋模型生成、原预算、质量阈值和 San 目标。95 项组合测试及 6 项冻结失败产物回放均通过；这是开发验证，不是新的模型生成通过率。'),
        ('code',"from pathlib import Path\nimport json\nfolder=Path(CHECKPOINT)\ndef load(name): return json.loads((folder/'inputs'/(name+'.json')).read_text(encoding='utf-8'))\nfocused,selected=load('focused'),load('selected')\nassert focused['tests']==95 and focused['successful'] and focused['failures']==0 and focused['errors']==0\nassert selected['samples']==6 and selected['effective_passed']==6 and selected['historical_files_unchanged']==3028\nassert selected['status_counts']=={'replayed':6}\nprint({'same_core_focused_tests':focused['tests'],'selected_frozen_replay_passed':selected['effective_passed'],'historical_files_unchanged':selected['historical_files_unchanged']})"),
        ('markdown','六项分别为 FormRulePlayground、IncidentResponseBoard、MediaReviewStudio、RuleBuilder、SchemaMappingWorkbench、WorkflowDiagramEditor。按原候选接受门评估，静态、编译运行、源基准、结构、视觉均满足配置阈值；原批次没有配置代表性交互，仍不宣称这些样本的全部功能等价。\n\nchecked 规则在源／目标同一原生 input、表达式与作用域匹配时，恢复空字符串布尔语义、实际 checked 属性和 defaultChecked。已有业务默认属性、value 的 checkbox／radio 模型语义、源 v-model、未知类型、不同参数或有副作用谓词均拒绝。专项使用真实浏览器验证原生点击、reset 和单选互斥。'),
        ('code',"for name,expected in [('checked_red',4),('ownership_red',3),('capture_red',3)]:\n    result=load(name)\n    assert result['failures']==expected and result['errors']==0\npartial=load('partial')\nassert partial['completed_modules']==18 and partial['completed_tests']==187\nassert partial['observed_failed_modules']==['test_general_repairs_v3']\nassert partial['unfinished_modules_not_claimed']\nprint({'earlier_full_attempt':'interrupted_not_full_pass','completed_modules':partial['completed_modules'],'completed_tests':partial['completed_tests'],'old_class_text_assertion_failure_preserved':True})"),
        ('markdown','循环规则已拒绝动态 `:[key]`、不透明 HTML／未知指令；只读 computed 要求双方方法体在数据读取转换后完整相同。AST 证明使用与代码标识符不冲突的抽象命名空间，区分实例状态、全局同名变量、回调参数和字面点号键；该命名空间不进入生成组件，也不是运行时公开实例代理。\n\n先前完整回归在 18 模块 187 项后中止，保留一条依赖旧 class 文本布局的失败。新断言检查完整静态类名／条件证明，未直接删除保护。v8／v18 测试中的版本断言更新到 v10，原行为断言保留。checked 的源默认属性反例是后续新增覆盖，不把旧 GREEN 冒充新增用例的同断言 RED／GREEN。'),
        ('code',"full,all70,real=load('full_protocol'),load('all70_protocol'),load('real_v5')\nassert full['module_count']==77 and full['expected_tests']==450\nassert all70['samples']==70 and not all70['unknown_model_calls_retried']\nassert real['completed']==70 and real['passed']==49\nprint({'current_full_regression_configured_tests':full['expected_tests'],'current_frozen_replay_configured_samples':all70['samples'],'real_v5_passed_unchanged':real['passed'],'real_v6_submitted':False})"),
        ('markdown','77 模块 450 项完整关联测试和当前全 70 项冻结回放已启动，结果尚待收齐。另需完成全部历史通过对照的当前质量回放，包括强制规范化后产物，不能只用“旧产物本来已通过”跳过新增规则保护；仓库外独立运行也须重测。\n\nExpenseTracker 的复制条件根节点和语法失败、其余生命周期／watch、嵌套状态、事件负载和动态键等问题继续按台账跟踪。共享 Prompt v10 增加根节点／分支归属和原生绑定约束，不发明确定性根合并，也未重新发送任何未知响应调用。下一轮真实 70 项尚未提交。'),
    ]
    cells=[];scope={'CHECKPOINT':str(output)};count=0
    for kind,source in sections:
        cell={'cell_type':kind,'metadata':{},'source':source.splitlines(keepends=True)}
        if kind=='code':
            count+=1;stream=io.StringIO()
            with contextlib.redirect_stdout(stream):
                exec(compile(ast.parse(source),'<native-coordinated-checkpoint>','exec'),scope)
            cell.update(execution_count=count,outputs=[{'output_type':'stream','name':'stdout','text':stream.getvalue().splitlines(keepends=True)}])
        cells.append(cell)
    write_once(output/'analysis.ipynb',{'cells':cells,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python'}},'nbformat':4,'nbformat_minor':5})
    write_once(output/'summary.json',{'scope':'coordinated_partial_iteration_not_real_model_rate','executed_python_ast_cells':count,
        'same_core_focused_tests':95,'selected_frozen_passed':6,'selected_frozen_samples':6,
        'complete_current_regression_verified':False,'complete_all70_verified':False,'next_real70_submitted':False,
        'implementation_sha256':core,'script_sha256':hashed(Path(__file__)),'model_calls':0,'cloud_database_access':False})
    write_once(output/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(output).as_posix()+'\n' for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({'checkpoint':output.name,'executed_python_ast_cells':count,'same_core_focused_tests':95,'selected_frozen_passed':6},ensure_ascii=True),flush=True)


if __name__=='__main__':
    main()
