"""Close same-version v16 evidence and execute the local analysis Notebook cells."""
from collections import Counter
from datetime import datetime
import ast,json
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding
from summarize_followup_v13 import verify

EVIDENCE=RUNS/'composed_v16_full_replay_20261127'
TESTS=ROOT/'migration_system/docs/verification/2026-11-27_full_v16_final'
OUTPUT=RUNS/'composed_v16_full_review_20261127'


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_review')
    tests=read(TESTS/'test-results.json');red=read(TESTS/'red/result.json');p=read(EVIDENCE/'protocol.json')
    rows=read(EVIDENCE/'results.json');summary=read(EVIDENCE/'summary.json');core=binding()
    standalone=read(ROOT/'migration_system/var/refactor-verification/full_v16_20261127.json')
    if not tests['successful'] or tests['implementation_sha256']!=core or p['implementation_sha256']!=core:
        raise ValueError('same_version_passing_tests_required')
    if len(rows)!=70 or len({r['component'] for r in rows})!=70:raise ValueError('full70_required')
    if any(r['status']=='replay_error' for r in rows):raise ValueError('reconcile_infrastructure_errors_first')
    if summary['reference_pass_now_failed']:raise ValueError('reconcile_reference_regressions_first')
    if standalone['status']!='standalone_verified' or standalone['actual_cloud_model_calls']!=0 or any(
        standalone['implementation_sha256'].get(k)!=v for k,v in core.items()):raise ValueError('standalone_version_mismatch')
    payloads={'full70_replay':verify(EVIDENCE),'same_version_regressions':verify(TESTS)}
    for name,digest in p['all_historical_input_sha256'].items():
        if hashed(RUNS/name)!=digest:raise ValueError('historical_file_changed:'+name)
    remaining=[];gates=Counter();changes=Counter()
    for row in rows:
        for step in row.get('steps',[]):
            gates[step['gate']['reason']]+=1
            for c in step['changes']:changes[str(c.get('rule')) if isinstance(c,dict) else ':'.join(c)]+=1
        if row['effective_passed']:continue
        entry={k:row[k] for k in ('component','sample_id','status')}
        if row['status']=='replayed':
            assessment=read(EVIDENCE/row['sample_id']/'effective-assessment.json')
            entry.update(dimensions=row['effective_dimensions'],codes=row['effective_codes'],
                diagnostics=assessment.get('diagnostics',[]),gate_decisions=[s['gate'] for s in row['steps']])
        else:entry['classification']='unknown_model_outcome_without_complete_accepted_code_not_retried'
        remaining.append(entry)
    summary.update(date=datetime.now().astimezone().date().isoformat(),current_tests=tests['tests_run'],
        test_modules=len(tests['module_results']),tests_successful=True,red_test_methods=red['tests_run'],
        red_failure_entries_including_subtests=red['failures'],red_errors=red['errors'],standalone_verified=True,
        payloads_verified=payloads,gate_reasons=dict(gates),local_rules_proposed=dict(changes),
        next_paid70_batch_started=False,remaining_old_artifacts_require_fresh_model_or_other_proven_fix=True)
    report='\n'.join(['# 事件校验与修复证据通用修复结果','',summary['date']+'。本轮保持完整SSM＋模型生成、San迁移目标及原质量门，修复规则与验证器不协调和模型修复缺失状态证据的问题。','',
        '## 修改范围','',
        '- 事件绑定从真实模板属性解析并比较类型化参数，支持San原生stop／prevent等前缀；只有已有源证明确认的self／Enter守卫才计为源事件保留。注释、data属性、未知前缀和错误参数不能冒充正确绑定。',
        '- DOM／控件差异的模型修复输入保留相关状态、计算属性和启动／回退方法及绑定图。重复观察继续去重，不追加整份完整评估，不机械发送无关样式或完整SSM。',
        '- 对源方法明确对应的匿名函数属性恢复方法语法，保留目标参数和实际方法体；仅合并纯字面量组件注册的重复键，保留最后值和首次键位置。未知归属、带副作用或迟声明的注册不自动合并。',
        '- 生成与修复共享约束补充存储键／回退数据、watch时序、内联选项归属和键盘守卫。没有整组件规则生成、组件名特判、手改产物、运行时代理或预算／阈值放宽。','',
        '## 同版验证','',
        f'- {tests["tests_run"]}项、{len(tests["module_results"])}模块回归通过。冻结v15运行相同{red["tests_run"]}个新增测试方法，{red["failures"]}个失败条目、{red["errors"]}个异常。',
        '- 独立目录真实AST、持久化LangGraph、API、前端、下载和浏览器验证通过；模型使用明确记录的响应替身，真实模型调用0。',
        f'- 70项冻结开发产物统一版本重放：{summary["effective_passed"]}通过，{len(remaining)}未通过／未知；此前v15为45/70。有效代码均重新捕获浏览器，拒绝候选仍不替换父版本。',
        '- 相对v15新增通过：'+('、'.join(summary['newly_passing']) or '无')+'；已通过参考项回退：无。',
        '- 真实模型v3的15/70、首次混合配置的12/70及全部旧失败不改写；本轮离线检查不能替代下一批真实模型通过率。','',
        '## 仍未通过的冻结产物','',
        *['- '+r['component']+'：'+('、'.join(r.get('codes',[])) or r['status']) for r in remaining],'',
        '## 下一批真实实验','',
        '下一批使用experiment子集70项重新模型生成，validation／test不运行，冻结同一实现和既有预算／阈值。旧TaskManager未知调用不自动恢复；新批次与旧任务分别保存。',
        '启动前仍需云库可连接、模型密钥及同指纹Worker在线。2026-11-27只读预检查云库返回1045，当前出口IP为222.183.184.90；应用账号访问需恢复。当前未改账号权限、未提交云任务。','',
        '## 证据','',
        '- 原始重放：../composed_v16_full_replay_20261127/',
        '- 回归：migration_system/docs/verification/2026-11-27_full_v16_final/',
        '- 首次RED测试环境缺少profile配置的失败记录另存于2026-11-27_full_v16，修正测试环境后重新验证；不计为生产修复或有效RED。',
        '- 2026-11-27_full_v16_verified保留第二次结果：有效RED及313项测试中两项旧上下文断言失败。只更新与新证据策略冲突的断言后，完整重跑另存final；生产实现未改。',
        '- 本目录summary.json、results.json、remaining.json、standalone.json、analysis.ipynb及SHA256SUMS.txt。',''])
    for name,value in (('summary.json',summary),('results.json',rows),('remaining.json',remaining),
                       ('standalone.json',standalone),('REPORT.md',report)):write_once(OUTPUT/name,value)
    sources=["summary", "[(r['component'],r.get('codes',[])) for r in remaining]"]
    cells=[{'id':'v16-report','cell_type':'markdown','metadata':{},'source':report}]
    scope={'summary':read(OUTPUT/'summary.json'),'remaining':read(OUTPUT/'remaining.json')}
    prelude="import json\nfrom pathlib import Path\nname='composed_v16_full_review_20261127'\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] if p.name==name and (p/'summary.json').exists())\nsummary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nremaining=json.loads((base/'remaining.json').read_text(encoding='utf-8'))\n"
    for i,expression in enumerate(sources,1):
        source=(prelude if i==1 else '')+expression;tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<analysis-cell>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<analysis-cell>','eval'),scope)
        cells.append({'id':'v16-result-'+str(i),'cell_type':'code','execution_count':i,'metadata':{},'source':source,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(OUTPUT/'analysis.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':2}},'cells':cells})
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True),flush=True)


if __name__=='__main__':main()
