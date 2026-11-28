"""Seal same-version tests, standalone check and all70 offline replay evidence."""
import ast,json
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,hashed,write_once
from replay_general_repairs_v3 import binding
from summarize_v4_v17 import verify

REPLAY=RUNS/'v4_parents_v17_scoped_full_replay_20261128'
TESTS=ROOT/'migration_system/docs/verification/2026-11-28_full_v17_scoped'
CATALOG=RUNS/'v4_failure_catalog_v17_20261127'
SUPPLEMENT=RUNS/'reused_source_contracts_v17_verified_20261128'
STANDALONE=ROOT/'migration_system/var/refactor-verification/20261128_v17_scoped_watch_timer.json'
OUT=RUNS/'v4_parents_v17_scoped_review_20261128'


def main():
    if OUT.exists():raise ValueError('choose_new_immutable_review')
    protocol=read(REPLAY/'protocol.json');summary=read(REPLAY/'summary.json');rows=read(REPLAY/'results.json')
    tests=read(TESTS/'test-results.json');catalog=read(CATALOG/'cases.json');core=binding()
    supplement=read(SUPPLEMENT/'test-results.json')
    standalone=read(STANDALONE)
    if not tests['successful'] or tests['implementation_sha256']!=core or protocol['implementation_sha256']!=core:
        raise ValueError('same_version_full_test_and_replay_required')
    if not supplement['successful'] or supplement['implementation_sha256']!=core:
        raise ValueError('same_version_reused_contract_witnesses_required')
    if supplement['test_sha256']!=hashed(ROOT/'migration_system/tests/test_reused_source_contract_witnesses_v17.py'):
        raise ValueError('supplemental_test_changed')
    tests={**tests,'tests_run':tests['tests_run']+supplement['tests_run'],
        'module_results':tests['module_results']+supplement['module_results']}
    if standalone['status']!='standalone_verified' or not standalone['isolated_outside_checkout']:
        raise ValueError('standalone_verification_required')
    if any(standalone['implementation_sha256'].get(k)!=v for k,v in core.items()):
        raise ValueError('standalone_core_must_match')
    for name,digest in standalone['implementation_sha256'].items():
        if hashed(ROOT/'migration_system'/name)!=digest:raise ValueError('standalone_implementation_changed')
    if len(rows)!=70 or len({r['sample_id'] for r in rows})!=70 or any(r['status']!='replayed' for r in rows):
        raise ValueError('full70_terminal_replay_required')
    if summary['historical_pass_now_failed']:raise ValueError('reconcile_historical_pass_regressions')
    payloads={name:verify(path) for name,path in [('replay',REPLAY),('tests',TESTS),('catalog',CATALOG),('reused_contracts',SUPPLEMENT)]}
    for name,digest in protocol['inputs_sha256'].items():
        if hashed(RUNS/name)!=digest:raise ValueError('historical_input_changed:'+name)
    old={r['sample_id']:r for r in catalog};current={r['sample_id']:r for r in rows}
    if set(old)!=set(current):raise ValueError('sample_set_changed')
    original_codes={c for r in catalog for c in r['final_diagnostic_codes']}
    codes=sorted(original_codes|{c for r in rows for c in r['effective_codes']})
    ledger=[]
    for code in codes:
        before=sorted(k for k,v in old.items() if code in v['final_diagnostic_codes'])
        after=sorted(k for k,v in current.items() if code in v['effective_codes'])
        ledger.append({'code':code,'original_samples':before,'current_replay_samples':after,
            'no_longer_observed_on_same_sample':sorted(set(before)-set(after)),
            'newly_observed_samples':sorted(set(after)-set(before)),
            'status':'remaining_after_current_rules' if after else 'not_observed_in_this_replay_not_global_elimination',
            'diagnostics_can_overlap_and_are_not_manual_defect_counts':True})
    sample_paths={r['id']:r['slug'] for r in read(RUNS/'real_system_experiment70_v4_20261127/samples.json')}
    remaining=[]
    for row in rows:
        if row['effective_passed']:continue
        assessment=read(REPLAY/sample_paths[row['sample_id']]/'effective-assessment.json')
        remaining.append({**row,'diagnostics':assessment['diagnostics'],
            'original_operational_status':old[row['sample_id']]['status'],
            'original_stop_reason':old[row['sample_id']]['stop_reason']})
    summary.update(tests=tests['tests_run'],test_modules=len(tests['module_results']),tests_successful=True,
        payloads_verified=payloads,source_failure_ledger_codes=len(ledger),original_diagnostic_codes=len(original_codes),
        all_original_codes_included=original_codes.issubset({r['code'] for r in ledger}),
        standalone_current_version_verified=True,standalone_sha256=hashed(STANDALONE),next_real70_started=False,
        status='same_version_repair_checkpoint_NOT_all_failures_resolved',
        dataset_evidence_class='post_development_repartition_internal_exploratory',
        original_unknown_model_calls_not_retried=True,not_a_claim_all_failures_resolved=True,
        next_batch_requires_matching_worker_restart=True)
    passed=summary['effective_passed'];n=len(rows);modules=len(tests['module_results'])
    report='\n'.join(['# 通用修复同版验证结果','',
        f'2026-11-28 汇总。v17 在真实 v4 冻结的 {n} 个最后接受产物上重新检查，{passed} 项通过、{n-passed} 项仍未通过；原先通过的 48 项没有回退。原始模型批次仍为 48/70，本次不代表新生成通过率。','',
        '## 验证范围','',
        f'{modules} 个关联模块、{tests["tests_run"]} 项测试全部通过（59 模块完整回归与 1 模块旧契约补充验证），完整回放与测试绑定同一组 {len(core)} 个实现文件。独立副本运行通过，禁止读取旧实验根目录；真实内部 AST、持久化 LangGraph、API／前端下载和工程交互夹具均已验证。工程夹具使用明确记录的模型替身，真实模型和云数据库调用均为 0。',
        f'完整回放重新获取浏览器证据，保留原接受门和最多 3 个规则候选槽，没有回放环境异常；{len(protocol["inputs_sha256"])} 个历史输入文件哈希未变。MonitoringDashboard 仅回放最后已接受代码，未知模型响应没有恢复或重发。','',
        '## 通用修复与边界','',
        '本轮涵盖模板事件操作数、源条件 class、数组容器重排、错误简写属性、原生双向绑定引号、源字面值事件赋值、methods 包装、业务 initData 包装和默认值修复接受门。新增 watcher 完整回调归属与闭合私有定时器句柄证明，均具有任意改名和拒绝反例。',
        'watcher 证明不替代调度／观察语义检查；不会擦除未知或晚注册监听。私有定时器证明核对固定 San／Vue 运行时的静态命名空间，保留延时、业务体、清理和逃逸检查。动态赋值仍只证明源码内部可达的普通 data 键，不承诺任意公开键。',
        '新增离线通过：'+('、'.join(summary['newly_passed']) or '无')+'。仅消除局部诊断或解除语法阻断的样本不记为整项通过。','',
        '## 剩余样本','',
        *['- '+r['component']+'：'+'、'.join(r['effective_codes']) for r in remaining],'',
        '## 记录与下一步','',
        f'diagnostic_ledger.json 纳入原始 {len(original_codes)} 种诊断及解阻后显露的诊断，共 {len(ledger)} 种；诊断重叠不等于人工缺陷数。remaining.json 保留具体定位、维度和接受门记录。Notebook 的三个代码单元由本地 Python AST 执行。',
        '旧批次、离线回放与下一轮真实生成分开计数。下一轮须在完成剩余问题分析后冻结协议，并确认 Worker 载入相同实现；不复用未知响应，不改旧结果，不改阈值或修复预算。',''])
    for name,value in [('summary.json',summary),('results.json',rows),('remaining.json',remaining),
                       ('diagnostic_ledger.json',ledger),('REPORT.md',report)]:write_once(OUT/name,value)
    inputs={'replay_manifest':hashed(REPLAY/'SHA256SUMS.txt'),'tests_manifest':hashed(TESTS/'SHA256SUMS.txt'),
        'supplemental_contracts_manifest':hashed(SUPPLEMENT/'SHA256SUMS.txt'),
        'catalog_manifest':hashed(CATALOG/'SHA256SUMS.txt'),'standalone':hashed(STANDALONE),
        'script':hashed(Path(__file__))}
    write_once(OUT/'input_sha256.json',inputs)
    prelude="import json\nfrom pathlib import Path\nname="+repr(OUT.name)+"\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] if p.name==name and (p/'summary.json').exists())\nsummary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nledger=json.loads((base/'diagnostic_ledger.json').read_text(encoding='utf-8'))\nrows=json.loads((base/'results.json').read_text(encoding='utf-8'))\n"
    cells=[{'id':'report','cell_type':'markdown','metadata':{},'source':report}];scope={}
    expressions=('summary',"[(r['code'],r['current_replay_samples']) for r in ledger if r['current_replay_samples']]",
        "[{'sample':r['sample_id'],'baseline':r['baseline_codes'],'remaining':r['effective_codes']} for r in rows if not r['effective_passed']]")
    for i,expression in enumerate(expressions,1):
        source=(prelude if i==1 else '')+expression;tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<analysis-cell>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<analysis-cell>','eval'),scope)
        cells.append({'id':'scoped-v17-analysis-'+str(i),'cell_type':'code','metadata':{},'execution_count':i,'source':source,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(OUT/'analysis.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':3}},'cells':cells})
    write_once(OUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUT).as_posix()+'\n' for p in sorted(OUT.rglob('*')) if p.is_file()))
    print(json.dumps({'output':OUT.name,'passed':passed,'remaining':len(remaining),
        'tests':tests['tests_run'],'modules':modules,'ledger_codes':len(ledger),'payloads':payloads},ensure_ascii=True),flush=True)


if __name__=='__main__':main()
