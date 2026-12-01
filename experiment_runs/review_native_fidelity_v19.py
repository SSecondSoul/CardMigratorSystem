"""Seal an executed Notebook of this native repair checkpoint, not a batch rate."""
import ast
import contextlib
import io
import json
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding


def main():
    out=RUNS/'v19_native_checkpoint_review_20261129'
    if out.exists():
        raise ValueError('immutable_output_required')
    evidence={
        'red':RUNS/'native_fidelity_v19_20261129/red/result.json',
        'first_attempt':RUNS/'native_fidelity_v19_20261129/green/result.json',
        'verified':RUNS/'native_fidelity_v19_verified_20261129/summary.json',
        'v18_suite':ROOT/'migration_system/docs/verification/2026-11-28_full_v18_intermediate/test-results.json',
        'v18_replay':RUNS/'v5_parents_v18_intermediate_full_replay_20261128/summary.json',
        'v5':RUNS/'real_system_experiment70_v5_20261128/summary.json',
    }
    core=binding()
    if read(evidence['verified'])['implementation_sha256']!=core:
        raise ValueError('native_checkpoint_same_core_required')
    for name,path in evidence.items():
        write_once(out/'inputs'/(name+'.json'),read(path))
    write_once(out/'input_sha256.json',{p.relative_to(ROOT).as_posix():hashed(p) for p in evidence.values()})
    content=[
        ('markdown','# 原生保真修复检查点\n\n本检查点记录源证明的局部原生绑定、有限 class 序列化和循环归属修复，不是新的模型实验。生成仍使用完整 SSM＋模型，历史真实 v5 为 49/70；下一轮真实 v6 尚未启动。'),
        ('code',"from pathlib import Path\nimport json\nfolder=Path(CHECKPOINT)\ndef load(name): return json.loads((folder/'inputs'/(name+'.json')).read_text(encoding='utf-8'))\nred,first,current=load('red'),load('first_attempt'),load('verified')\nassert (red['tests'],red['failures'],red['errors'])==(13,9,0)\nassert (first['tests'],first['failures'],first['errors'])==(13,2,0)\nassert current['tests']==13 and current['successful']\nprint({'initial_failures':red['failures'],'first_attempt_failures':first['failures'],'current_tests':current['tests'],'current_passed':current['successful']})"),
        ('markdown','初次新实现的两项失败来自测试直接比较 Vue `:key` 与 San `trackby` 的原始编译树。修正测试为生产已有 SSM 投影后，严格 DOM／控件状态断言保留，并增加静态 class 检查。初始失败和测试副本保留，不能称为同断言 RED／GREEN。\n\n有限 class 证明在局部修复和静态校验器间复用；不降低阈值，不把属性缺失设为比较豁免。反例保留错误条件、类名、未知键、函数调用、超出分支上限、源 v-model、自定义控件和循环作用域变化。'),
        ('code',"old_suite,old_replay,real=load('v18_suite'),load('v18_replay'),load('v5')\nassert old_suite['successful'] and old_suite['tests_run']==396\nassert old_replay['samples']==70 and old_replay['effective_passed']==51\nassert old_replay['historical_pass_now_failed']==[]\nassert real['completed']==70 and real['passed']==49\nprint({'intermediate_tests':old_suite['tests_run'],'intermediate_offline_passed':old_replay['effective_passed'],'real_v5_passed':real['passed'],'separate_fingerprints_not_pooled':True})"),
        ('markdown','396 项及 51 项离线通过属于更早中间实现，不覆盖本检查点原生增量。当前 72 模块关联回归及 8 项相关冻结失败回放另行收集；完整回归已观察到一条旧测试依赖先前 class 字面布局的失败，尚未修订或放行。\n\nchecked 属性反映、生命周期／watch 顺序、缺失业务节点和未证明动态键等问题仍需继续处理；全部历史通过对照的同版质量回放和下一轮真实 70 项尚未完成。'),
    ]
    cells=[];scope={'CHECKPOINT':str(out)};count=0
    for kind,source in content:
        cell={'cell_type':kind,'metadata':{},'source':source.splitlines(keepends=True)}
        if kind=='code':
            count+=1;stream=io.StringIO()
            with contextlib.redirect_stdout(stream):exec(compile(ast.parse(source),'<native-checkpoint>','exec'),scope)
            cell.update(execution_count=count,outputs=[{'name':'stdout','output_type':'stream','text':stream.getvalue().splitlines(keepends=True)}])
        cells.append(cell)
    notebook={'cells':cells,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'language_info':{'name':'python'}},'nbformat':4,'nbformat_minor':5}
    write_once(out/'analysis.ipynb',notebook)
    write_once(out/'summary.json',{'scope':'partial_development_checkpoint_not_finished_iteration',
        'executed_python_ast_cells':count,'native_focused_tests':13,'native_focused_passed':True,
        'real_v5_passed':49,'real_v6_submitted':False,'full_current_regression_complete':False,
        'implementation_sha256':core,'script_sha256':hashed(Path(__file__))})
    write_once(out/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(out).as_posix()+'\n' for p in sorted(out.rglob('*')) if p.is_file()))
    print(json.dumps({'checkpoint':out.name,'executed_python_ast_cells':count,'scope':'partial_development_not_real_model_rate'},ensure_ascii=True),flush=True)


if __name__=='__main__':
    main()
