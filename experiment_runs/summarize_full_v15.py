"""Verify current full-corpus evidence, keep raw failures and historical rates."""
from collections import Counter
from datetime import datetime
import ast,json
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding
from summarize_followup_v13 import verify

EVIDENCE=RUNS/'composed_v15_full_replay_20261126'
TESTS=ROOT/'migration_system/docs/verification/2026-11-26_full_v15'
OUTPUT=RUNS/'composed_v15_full_review_20261126'


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_review')
    tests=read(TESTS/'test-results.json');red=read(TESTS/'red/result.json');p=read(EVIDENCE/'protocol.json')
    rows=read(EVIDENCE/'results.json');summary=read(EVIDENCE/'summary.json');core=binding()
    standalone=read(ROOT/'migration_system/var/refactor-verification/full_v15_20261126.json')
    if not tests['successful'] or tests['implementation_sha256']!=core or p['implementation_sha256']!=core:
        raise ValueError('same_version_passing_tests_required')
    if len(rows)!=70 or len({r['component'] for r in rows})!=70:raise ValueError('full70_required')
    if any(r['status']=='replay_error' for r in rows):raise ValueError('infrastructure_failures_require_separate_reconciliation')
    if standalone['status']!='standalone_verified' or standalone['actual_cloud_model_calls']!=0 or any(
        standalone['implementation_sha256'].get(k)!=v for k,v in core.items()):raise ValueError('standalone_version_mismatch')
    payloads={'full70_replay':verify(EVIDENCE),'same_version_regressions':verify(TESTS)}
    for name,digest in p['all_historical_input_sha256'].items():
        if hashed(RUNS/name)!=digest:raise ValueError('historical_file_changed:'+name)
    results=[];remaining=[];changes=Counter()
    for row in rows:
        r=dict(row);r.pop('v8_effective_passed',None);r.pop('parent_origin',None)
        r['scope']='current_full70_frozen_development_NOT_new_model_generation'
        if r['status']=='replayed':
            prefix='baseline'
            for step in r['steps']:
                for c in step['changes']:changes[str(c.get('rule')) if isinstance(c,dict) else ':'.join(c)]+=1
                if step['gate']['accepted'] and step['candidate_sha256']==r['effective_sha256']:prefix='step-'+str(step['number'])
            folder=EVIDENCE/r['sample_id'];capture=folder/(prefix+'-browser.json');raw=read(capture)
            r['runtime_capture']={'path':str(capture.relative_to(RUNS)),'sha256':hashed(capture)}
            r['runtime_errors']=raw['san']['errors'];r['runtime_warnings']=raw['san']['warnings']
            if not r['effective_passed']:
                assessment=read(folder/'effective-assessment.json')
                remaining.append({'component':r['component'],'sample_id':r['sample_id'],'status':r['status'],
                    'dimensions':r['effective_dimensions'],'codes':r['effective_codes'],
                    'runtime_errors':r['runtime_errors'],'runtime_warnings':r['runtime_warnings'],
                    'source_contract_refusals':[{'code':d['code'],'location':d.get('location'),
                        'refusals':(d.get('details') or {}).get('refusals',[])}
                        for d in assessment.get('diagnostics',[]) if (d.get('details') or {}).get('refusals')],
                    'dom_examples':[d.get('differences',[])[:5] for d in assessment.get('diagnostics',[]) if d['code']=='rendered_dom_mismatch'],
                    'gate_decisions':[s['gate'] for s in r['steps']]})
        else:
            remaining.append({'component':r['component'],'status':r['status'],
                'classification':'unknown_model_outcome_without_complete_accepted_code_not_retried'})
        results.append(r)
    date=datetime.now().astimezone().date().isoformat()
    summary.update(date=date,current_tests=tests['tests_run'],test_modules=len(tests['module_results']),
        tests_successful=True,red_test_methods=red['tests_run'],red_failure_entries_including_subtests=red['failures'],
        red_errors=red['errors'],standalone_verified=True,payloads_verified=payloads,
        local_rules_proposed=dict(changes),last_full_offline_v9_passed=43,real_model_v3_passed_unchanged=15,
        first_mixed70_passed_unchanged=12,all_repairs_completed=False,next_paid70_batch_started=False)
    lines=['# 源码传输和事件方法归属修复的全量结果','',
        date+'。修正Windows临时源码写入的换行损坏，并用导出父组件的AST可调用方法证明替代事件方法名文本搜索。全部70项冻结产物采用同一版本重新检查，保留未知模型结果和实际失败，不调用真实模型。目录中的20261126为本次运行启动日期。','',
        '## 通用修复','',
        '可信适配层用UTF-8字节写入临时Vue文件，避免已有CRLF被write_text扩展为CRCRLF、在内联模板中产生额外空行。上传原件不改，真正的额外模板空行仍保留；LF与CRLF的同一源码可得到相同的源定义匹配、诊断和修复候选。',
        '事件方法存在性复用现有导出父组件AST元数据：普通／引号方法、函数属性、常量绑定函数均可识别；注释、字符串、方法调用、未导出的函数或子组件方法不能冒充父方法。重复、非可调用、被改写或未知归属继续失败。',
        '没有新增生成路线，未改SSM＋模型策略、生成／修复Prompt、模型预算、候选门、质量阈值或已有失败；引擎来源清单保留原SHA及显式演进标签。','',
        '## 同版验证','',
        f'- {tests["tests_run"]}项、{len(tests["module_results"])}模块关联回归通过。旧v14运行相同{red["tests_run"]}个新增测试方法，记录{red["failures"]}个失败条目（包括同一方法的多个子场景），异常{red["errors"]}个。',
        '- 独立目录真实AST、持久化LangGraph、API、前端、下载及浏览器验证通过，模型为明确记录响应测试替身；原数据库未更新。',
        f'- 当前冻结产物完整配置检查通过{summary["effective_passed"]}/70；上一轮完整v9离线为43/70。真实v3新模型批次仍为15/70，首次混合配置仍12/70，不回写成当前离线结果。',
        '- 相对各组件明确选择的已接受父版本，新通过：'+('、'.join(summary['newly_passing']) or '无')+'。',
        '- 已选参考通过项当前失败：'+('、'.join(summary['reference_pass_now_failed']) or '无')+'。',
        '- 每项基线与候选均重新捕获浏览器；拒绝候选不替换有效父版本。无完整有效代码的未知模型结果不自动重试。','',
        '## 剩余问题','']
    for r in remaining:
        lines.extend(['### '+r['component'],'',
            ('状态：'+r['status']+'。未知模型结果未重试。' if r['status']!='replayed' else
             '诊断：'+('、'.join(r['codes']) or '无静态错误但其他检查仍未满足')+'。编译／运行 '+r['dimensions']['compile_runtime']+'。'),''])
    lines.extend(['## 下一批实验前的工作','',
        '整体修复仍在进行；针对剩余实际业务丢失、初始化／watch／事件／共享记录与DOM差异继续分根因闭环，不以更宽阈值或反复试跑替代修复。固定最终版本并核验API／Worker指纹后，才新建下一批70项真实模型实验。',
        '本轮没有调用真实模型、访问云数据库或重启用户服务；没有运行validation/test子集。报告和Notebook与原始结果、拒绝记录及历史版本分别保存。','',
        '## 证据入口','',
        '- ../composed_v15_full_replay_20261126/：全量原始重放、候选、截图及有效代码。',
        '- 根目录migration_system/docs/verification/2026-11-26_full_v15/：旧版RED、同版回归和实现快照。',
        '- 同级summary.json、results.json、remaining.json、standalone.json和analysis.ipynb。',''])
    report='\n'.join(lines)
    for name,value in (('summary.json',summary),('results.json',results),('remaining.json',remaining),
                       ('standalone.json',standalone),('REPORT.md',report)):write_once(OUTPUT/name,value)
    cells=[{'id':'v15-full-report','cell_type':'markdown','metadata':{},'source':report},
        {'id':'v15-full-summary','cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
         'source':"import json\nfrom pathlib import Path\nname='composed_v15_full_review_20261126'\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] if p.name==name and (p/'summary.json').exists())\nsummary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nsummary"},
        {'id':'v15-full-remaining','cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
         'source':"remaining=json.loads((base/'remaining.json').read_text(encoding='utf-8'))\n[(r['component'],r.get('codes',[])) for r in remaining]"}]
    for c in cells:
        if c['cell_type']=='code':ast.parse(c['source'])
    write_once(OUTPUT/'analysis.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{},'cells':cells})
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True),flush=True)


if __name__=='__main__':main()
