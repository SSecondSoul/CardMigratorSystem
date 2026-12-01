"""Executed final Notebook, admitted only after complete same-core evidence."""
import argparse,ast,contextlib,io,json
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,write_once,hashed,inside
from replay_general_repairs_v3 import PROJECT,binding
from verify_v20_next_batch import TESTS,CONTROLS,REPLAY,sealed


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--standalone',required=True)
    parser.add_argument('--batch',required=True)
    args=parser.parse_args();dest=RUNS/'v20_final_ready_review_20261130'
    if dest.exists():raise ValueError('immutable_output_required')
    from run_experiment import batch_dir
    batch=batch_dir(args.batch);core=binding();standalone=inside(ROOT/args.standalone,PROJECT/'var')
    manifests={name:sealed(folder) for name,folder in [('tests',TESTS),('controls',CONTROLS),('replay',REPLAY)]}
    paths={'tests':TESTS/'test-results.json','controls':CONTROLS/'summary.json','replay':REPLAY/'summary.json',
        'replay_rows':REPLAY/'results.json','standalone':standalone,'batch_gate':batch/'prepare-verification.json',
        'batch_summary':batch/'summary.json','real_v5':RUNS/'real_system_experiment70_v5_20261128/summary.json',
        'parser_diff':RUNS/'source_parser_v20_differential_20261129/summary.json'}
    for folder in (TESTS,CONTROLS,REPLAY):
        if read(folder/'protocol.json')['implementation_sha256']!=core:raise ValueError('same_core_evidence_required')
    payload={name:{'path':p.relative_to(ROOT).as_posix(),'sha256':hashed(p),'value':read(p)} for name,p in paths.items()}
    v={name:r['value'] for name,r in payload.items()}
    if not v['tests']['successful'] or v['tests']['tests_run']!=468 or len(v['tests']['module_results'])!=81:
        raise ValueError('complete468_passing_suite_required')
    if v['controls']['ordinary_replay_passed']!=124 or v['controls']['new_normalization_regressions']:
        raise ValueError('complete_historical_protection_required')
    if v['replay']['samples']!=70 or v['replay']['historical_pass_now_failed'] or v['replay']['status_counts']!={'replayed':70}:
        raise ValueError('all70_no_prior_pass_regression_required')
    if v['standalone']['status']!='standalone_verified' or not v['standalone']['isolated_outside_checkout']:
        raise ValueError('standalone_required')
    if any(hashed(PROJECT/name)!=digest for name,digest in v['standalone']['implementation_sha256'].items()):
        raise ValueError('standalone_core_changed')
    if v['batch_gate']['status']!='prepared_verified_waiting_for_matching_worker' or v['batch_summary']['model_calls']!=0 or v['batch_summary']['completed']!=0:
        raise ValueError('verified_prepared_not_started_batch_required')
    write_once(dest/'evidence.json',payload)
    sections=[
        ('markdown','# 本轮通用修复与下一轮真实回归准备\n\n本轮以真实 v5 的 70 项为开发回归基线，保留原 49/70 和 MonitoringDashboard 的未知调用。下列离线通过数属于既有冻结产物的开发验证，不替换真实结果，也不作为未接触数据的独立测试。'),
        ('code',"from pathlib import Path\nimport json\ne=json.loads((Path(CHECKPOINT)/'evidence.json').read_text(encoding='utf-8'))\nv={k:r['value'] for k,r in e.items()}\nassert v['tests']['successful'] and v['tests']['tests_run']==468\nassert len(v['tests']['module_results'])==81\nassert v['controls']['witnesses']==124 and v['controls']['ordinary_replay_passed']==124\nassert not v['controls']['new_normalization_regressions']\nassert v['replay']['samples']==70 and not v['replay']['historical_pass_now_failed']\nassert v['standalone']['status']=='standalone_verified'\nassert v['real_v5']['passed']==49 and v['real_v5']['completed']==70\nprint({'same_core_tests':468,'test_modules':81,'historical_witnesses_protected':124,'offline_frozen_passed':v['replay']['effective_passed'],'real_v5_passed_unchanged':49})"),
        ('markdown','## 通用修改及其边界\n\n生成与修复共享 San Prompt v10，保留完整 SSM 生成、诊断驱动修复，以及原 3 轮预算和接受门。修复上下文补齐本轮诊断分类，不再机械追加整份完整评估；相关方法、默认值、子组件及必要定位保留。\n\n规则与校验协调处理转义后的内联模板、实际组件注册标签、源归属事件与结构、单向原生绑定、checked 默认状态、有限 class 字符串及只读 computed 依赖；不按组件名写分支，不手改冻结 Vue 或 San，不引入整组件规则编译或公开实例代理。真实 DOM、控件值、结构和样式仍参加原检查，不能用截图相同豁免语义失败。\n\n旧 SSM 提取器读取重复 methods 时错误地选第一组，现按 JavaScript 最后有效定义处理，并与源静态契约检查对齐。覆盖定义有副作用、展开、动态键或访问器时不作猜测。目标 San 的重复方法检查仍保留。70 源码差分只有 TodoList 的解析对象发生预期变化，原始源码块不变。\n\n数组事务证明支持单次借用后明确复制，并可跨越参数／字面值组成的源等价提前返回守卫。仍核对完整守卫、索引、别名闭合及提交时机，拒绝外泄、额外引用、副作用和错误提交；正确产物不重写。'),
        ('code',"from collections import Counter\nassert v['parser_diff']['changed_sources']==['TodoList']\nassert v['parser_diff']['unchanged_sources']==69 and v['parser_diff']['all_original_source_blocks_preserved']\nrows=v['replay_rows']\nfor level in ['simple','medium','complex']:\n group=[r for r in rows if r['complexity']==level]\n print({'complexity':level,'passed':sum(r['effective_passed'] for r in group),'samples':len(group)})\nprint({'remaining_diagnostics':dict(Counter(c for r in rows if not r['effective_passed'] for c in r.get('effective_codes',[])))})"),
        ('markdown','## 下一轮协议\n\n下一轮沿用相同 70 份源码和顺序、SSM＋真实模型生成、3 轮修复、原模型配置和质量阈值；每项新建任务，不复用旧成功产物，也不重发旧未知调用。所有 70 项从 few-shot 选择中排除，不读取参考 San 作为模型输入，不执行 validation/test 子集。\n\n未配置的交互仍记 not_run，不宣称任意输入或全部公开 API 等价。通过离线准入只表示可以启动下一轮真实回归，不意味着新一轮已通过；仍由匹配 Worker 的真实结果判定。'),
        ('code',"gate=v['batch_gate'];batch=v['batch_summary']\nassert gate['same70_sources_verified'] and gate['standalone_verified']\nassert gate['tests_passed']==468 and gate['historical_witnesses_passed']==124\nassert gate['jobs_submitted']==0 and gate['model_calls_triggered']==0\nassert batch['configured']==70 and batch['completed']==0 and batch['model_calls']==0\nprint({'next_batch':gate['batch_id'],'prepared_verified':True,'real_jobs_submitted':0,'real_model_calls':0,'worker_match_still_required':True})"),
    ]
    cells=[];scope={'CHECKPOINT':str(dest)};count=0
    for kind,source in sections:
        cell={'cell_type':kind,'metadata':{},'source':source.splitlines(keepends=True)}
        if kind=='code':
            count+=1;stream=io.StringIO()
            with contextlib.redirect_stdout(stream):exec(compile(ast.parse(source),'<final-v20-review>','exec'),scope)
            cell.update(execution_count=count,outputs=[{'output_type':'stream','name':'stdout','text':stream.getvalue().splitlines(keepends=True)}])
        cells.append(cell)
    if core!=binding():raise ValueError('core_changed_during_notebook')
    write_once(dest/'analysis.ipynb',{'cells':cells,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python'}},'nbformat':4,'nbformat_minor':5})
    write_once(dest/'summary.json',{'scope':'same_core_offline_readiness_not_fresh_model_rate','executed_python_ast_cells':count,
        'implementation_sha256':core,'tests_passed':468,'historical_witnesses_passed':124,
        'offline_passed':v['replay']['effective_passed'],'real_v5_passed_unchanged':49,'next_real70_prepared':True,
        'next_real70_started':False,'model_calls':0,'cloud_database_access':False,'manifests_sha256':manifests,
        'script_sha256':hashed(Path(__file__))})
    write_once(dest/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(dest).as_posix()+'\n' for p in sorted(dest.rglob('*')) if p.is_file()))
    print(json.dumps({'checkpoint':dest.name,'executed_python_ast_cells':count,'same_core_tests':468,'model_calls':0},ensure_ascii=True),flush=True)


if __name__=='__main__':main()
