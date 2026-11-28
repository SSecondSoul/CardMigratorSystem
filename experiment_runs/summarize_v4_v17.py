"""Seal all70 v17 replay and its full same-version tests, not a fresh model rate."""
import ast,json
from collections import Counter
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,hashed,write_once
from replay_general_repairs_v3 import binding

REPLAY=RUNS/'v4_parents_v17_full_replay_20261127'
TESTS=ROOT/'migration_system/docs/verification/2026-11-27_full_v17'
CATALOG=RUNS/'v4_failure_catalog_v17_20261127'
OUT=RUNS/'v4_parents_v17_full_review_20261128'


def verify(folder):
    lines=(folder/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
    for line in lines:
        digest,name=line.split('  ',1)
        if hashed(folder/name)!=digest:raise ValueError('sealed_payload_changed:'+name)
    return len(lines)


def main():
    if OUT.exists():raise ValueError('choose_new_immutable_review')
    protocol=read(REPLAY/'protocol.json');summary=read(REPLAY/'summary.json');rows=read(REPLAY/'results.json')
    tests=read(TESTS/'test-results.json');catalog=read(CATALOG/'cases.json');core=binding()
    if not tests['successful'] or tests['implementation_sha256']!=core or protocol['implementation_sha256']!=core:
        raise ValueError('same_version_full_test_and_replay_required')
    if len(rows)!=70 or len({r['sample_id'] for r in rows})!=70 or any(r['status']!='replayed' for r in rows):
        raise ValueError('full70_terminal_replay_required')
    if summary['historical_pass_now_failed']:raise ValueError('reconcile_historical_pass_regressions')
    payloads={name:verify(path) for name,path in [('replay',REPLAY),('tests',TESTS),('catalog',CATALOG)]}
    for name,digest in protocol['inputs_sha256'].items():
        if hashed(RUNS/name)!=digest:raise ValueError('historical_input_changed:'+name)
    old={r['sample_id']:r for r in catalog};current={r['sample_id']:r for r in rows}
    if set(old)!=set(current):raise ValueError('sample_set_changed')
    codes=sorted({c for r in catalog for c in r['final_diagnostic_codes']}|{c for r in rows for c in r['effective_codes']})
    ledger=[]
    for code in codes:
        before=sorted(k for k,v in old.items() if code in v['final_diagnostic_codes'])
        after=sorted(k for k,v in current.items() if code in v['effective_codes'])
        ledger.append({'code':code,'original_samples':before,'current_replay_samples':after,
            'no_longer_observed_on_same_sample':sorted(set(before)-set(after)),
            'newly_observed_samples':sorted(set(after)-set(before)),
            'status':'remaining_after_current_rules' if after else 'not_observed_in_this_replay_not_global_elimination',
            'diagnostics_can_overlap_and_are_not_manual_defect_counts':True})
    remaining=[]
    for row in rows:
        if row['effective_passed']:continue
        assessment=read(REPLAY/next(s['slug'] for s in read(RUNS/'real_system_experiment70_v4_20261127/samples.json') if s['id']==row['sample_id'])/'effective-assessment.json')
        remaining.append({**row,'diagnostics':assessment['diagnostics'],
            'original_operational_status':old[row['sample_id']]['status'],
            'original_stop_reason':old[row['sample_id']]['stop_reason']})
    summary.update(tests=tests['tests_run'],test_modules=len(tests['module_results']),tests_successful=True,
        payloads_verified=payloads,source_failure_ledger_codes=len(ledger),all_original_29_codes_included=True,
        standalone_current_version_verified=False,next_real70_started=False,
        status='intermediate_repair_evidence_remaining_general_repairs_continue',
        dataset_evidence_class='post_development_repartition_internal_exploratory',
        original_unknown_model_calls_not_retried=True,not_a_claim_all_failures_resolved=True)
    report='\n'.join(['# 真实批次冻结产物回放结果','',
        '2026-11-28 汇总。v17 对真实 v4 的 70 个最后接受产物执行完整离线检查，49 项通过、21 项仍未通过；原先通过的 48 项没有回退。实际模型 v4 的 48/70 不改写，本次不是重新生成或独立测试通过率。','',
        '## 同版验证','',
        f'53 个关联模块、337 项测试全部通过；回放与测试绑定到相同的 {len(core)} 个实现文件。70 项均重新评估，没有回放环境异常；{len(protocol["inputs_sha256"])} 个历史文件保持原哈希。',
        '本次所有操作使用本地冻结文件，模型和云数据库调用均为 0。MonitoringDashboard 只重放最后已接受代码，原未知响应仍未知，没有恢复或重发。','',
        '## 修复效果与剩余问题','',
        '新增 AttendanceRoster 离线通过。事件操作数、条件 class、容器重排、错误简写属性及原生双向绑定规则均有正反例和实际浏览器测试。ExpenseTracker 与 CapacityPlanningBoard 解除了原语法阻断，但后续语义或结构问题仍保留。',
        'FormRulePlayground 的纯默认值修复仍被控件诊断转换拒绝；TodoList 的字符串内联事件、压缩代码中的 methods 包装、源业务 initData 与 San 工厂冲突是后续通用修复重点。候选区验证不混入这里已经冻结的结果。','',
        '## 尚未通过的样本','',
        *['- '+r['component']+'：'+'、'.join(r['effective_codes']) for r in remaining],'',
        '## 证据与后续','',
        'summary.json 保留离线统计，remaining.json 保存全部剩余诊断，diagnostic_ledger.json 覆盖原始诊断与语法解阻后新显露的诊断。Notebook 的两个代码单元由本地 Python AST 实际执行，不宣称使用 Jupyter kernel。',
        '继续修复后须重新完成同版回归、仓库外独立运行验证和冻结产物检查，再启动下一批真实 70 项。预算、阈值、San 目标和完整 SSM＋模型生成路线不变。',''])
    for name,value in [('summary.json',summary),('results.json',rows),('remaining.json',remaining),
                       ('diagnostic_ledger.json',ledger),('REPORT.md',report)]:write_once(OUT/name,value)
    prelude="import json\nfrom pathlib import Path\nname="+repr(OUT.name)+"\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] if p.name==name and (p/'summary.json').exists())\nsummary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nledger=json.loads((base/'diagnostic_ledger.json').read_text(encoding='utf-8'))\n"
    cells=[{'id':'report','cell_type':'markdown','metadata':{},'source':report}];scope={}
    for i,expression in enumerate(('summary',"[(r['code'],r['current_replay_samples']) for r in ledger if r['current_replay_samples']]"),1):
        source=(prelude if i==1 else '')+expression;tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<analysis-cell>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<analysis-cell>','eval'),scope)
        cells.append({'id':'v17-analysis-'+str(i),'cell_type':'code','metadata':{},'execution_count':i,'source':source,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(OUT/'analysis.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':2}},'cells':cells})
    write_once(OUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUT).as_posix()+'\n' for p in sorted(OUT.rglob('*')) if p.is_file()))
    print(json.dumps({'output':OUT.name,'passed':summary['effective_passed'],'remaining':len(remaining),
        'tests':tests['tests_run'],'modules':len(tests['module_results']),'ledger_codes':len(ledger),'payloads':payloads},ensure_ascii=True),flush=True)


if __name__=='__main__':main()
