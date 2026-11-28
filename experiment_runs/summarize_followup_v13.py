"""Verify fixed v13 evidence and produce the next offline review, no DB/model."""
import ast,json
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding

EVIDENCE=RUNS/'composed_v13_followup_replay_20261126'
TESTS=ROOT/'migration_system/docs/verification/2026-11-26_followup_v13'
OUTPUT=RUNS/'composed_v13_followup_review_20261126'


def verify(root):
    entries=[line.split('  ',1) for line in (root/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()]
    for digest,name in entries:
        if hashed(root/name)!=digest:raise ValueError('frozen_file_changed:'+name)
    return len(entries)


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_review')
    protocol=read(EVIDENCE/'protocol.json');tests=read(TESTS/'test-results.json');red=read(TESTS/'red/result.json')
    standalone=read(ROOT/'migration_system/var/refactor-verification/composed_v13_20261126.json')
    if not tests['successful'] or binding()!=protocol['implementation_sha256'] or tests['implementation_sha256']!=binding():
        raise ValueError('fixed_implementation_tests_required')
    if standalone['status']!='standalone_verified' or standalone['actual_cloud_model_calls']!=0 or any(
        standalone['implementation_sha256'].get(k)!=v for k,v in binding().items()):raise ValueError('standalone_version_mismatch')
    payloads={'replay':verify(EVIDENCE),'regressions':verify(TESTS),'previous_v12_review':verify(RUNS/'composed_v12_followup_review_20261126')}
    for root,entries in ((RUNS/'composed_v12_followup_replay_20261126',protocol['reference_files_sha256']),
                         (RUNS,protocol['historical_input_sha256'])):
        for name,digest in entries.items():
            if hashed(root/name)!=digest:raise ValueError('historical_file_changed:'+name)
    results=[]
    for row in read(EVIDENCE/'results.json'):
        r=dict(row);r['v12_recorded_effective_passed']=r.pop('v8_effective_passed')
        r['effective_parent_origin']='v12_gate_effective_hash_verified_not_rejected_candidate';r.pop('parent_origin',None)
        prefix='baseline'
        for step in r['steps']:
            if step['gate']['accepted'] and step['candidate_sha256']==r['effective_sha256']:prefix='step-'+str(step['number'])
        capture=EVIDENCE/r['sample_id']/(prefix+'-browser.json');raw=read(capture)
        r['runtime_capture']={'relative_path':str(capture.relative_to(RUNS)),'sha256':hashed(capture)}
        r['runtime_errors']=raw['san']['errors'];r['runtime_warnings']=raw['san']['warnings'];results.append(r)
    monitoring=next(r for r in results if r['component']=='MonitoringDashboard')
    summary=read(EVIDENCE/'summary.json')
    summary.update(date='2026-11-26',tests_run=tests['tests_run'],test_modules=len(tests['module_results']),tests_successful=True,
        red_tests=red['tests_run'],red_failures=red['failures'],red_errors=red['errors'],standalone_verified=True,
        verified_payloads=payloads,full70_current_passrate='not_measured',last_full_corpus_offline={'version':'v9','passed':43,'total':70},
        real_model_v3_passes=15,first_mixed70_passes=12,monitoring_compile_runtime=monitoring['effective_dimensions']['compile_runtime'],
        monitoring_runtime_errors=len(monitoring['runtime_errors']),monitoring_runtime_warnings=len(monitoring['runtime_warnings']),
        all_repairs_completed=False,next_paid70_batch_started=False)
    lines=['# 内联子组件初始状态恢复结果','',
        '2026-11-26。根据源码注册关系恢复缺失的常量状态，并将有限的 prop 浅复制初始化移到首次渲染前的 inited 阶段。不是整组件规则生成；所有候选仍走真实检查与原回退门。','',
        '## 修复范围','',
        '新增 browser/inline-initial-state.mjs，由既有 target-syntax.mjs 的生产规范化入口调用。只有注册归属明确、源码数据工厂仅返回受支持纯值、业务字段不冲突时才恢复缺失字段；目标已存在的值和复杂工厂不覆盖。',
        '对于源码 {...this.prop} 的浅复制，只接纳明确声明的 prop、可辨认的错误直接引用或空占位值；保留浅复制，不改为别名或深克隆。无未知 computed、watch、创建前钩子或非空 inited 时，initData 提供对象占位，在 inited 中恢复源浅复制。不能证明的初始化仍保留诊断。',
        '生成／修复 Prompt、模型预算、阈值和候选门未变；没有组件名特判、公开实例代理或整组件规则生成。','',
        '## 同版验证','',
        f'- {tests["tests_run"]} 项、{len(tests["module_results"])} 模块关联回归全部通过。相同 {red["tests_run"]} 项新增测试在冻结 v12 上 {red["failures"]} 失败、{red["errors"]} 异常；前后证据保留。',
        '- 独立目录实际 AST、持久化 LangGraph、API、前端、下载和浏览器验证通过；模型为明确的记录响应替身，真实云调用 0，原数据库未更新。',
        f'- 六项冻结重放完整配置检查通过 {summary["effective_passed"]}/6；新增通过：'+('、'.join(summary['newly_passing']) or '无')+'；已选原通过项回退：'+('、'.join(summary['selected_previous_pass_now_failed']) or '无')+'。',
        f'- MonitoringDashboard 的编译／运行维度为 {monitoring["effective_dimensions"]["compile_runtime"]}，浏览器错误 {len(monitoring["runtime_errors"])} 条、警告 {len(monitoring["runtime_warnings"])} 条。其他维度仍按实际失败记录。','',
        '## 逐项结果','']
    for r in results:
        lines.extend(['### '+r['component'],'',
            '完整配置检查'+('通过' if r['effective_passed'] else '未通过')+'；编译／运行 '+r['effective_dimensions']['compile_runtime']+'。',
            '诊断：'+('、'.join(r['effective_codes']) or '无')+'。',
            '候选门：'+('；'.join(s['gate']['reason']+(' 接受' if s['gate']['accepted'] else ' 拒绝并保留父版本') for s in r['steps']) or '无新代码候选')+'。',''])
    lines.extend(['## 尚未闭合的工作','',
        '本轮仍未完成所有通用修复，也未启动下一批付费 70 项。接下来继续父组件 prop 派生初始化、事件及模板表达式、watch 调度、共享记录写回和真实 DOM 差异，再做同版全量离线回归后固定新实验配置。',
        '其余样本沿用有版本标记的历史诊断，不能将六项局部重放外推为新 70 项通过率。上次完整离线 v9 为 43/70，真实模型 v3 为 15/70，首次混合配置为 12/70；TaskManager 未知模型结果不自动重试。',
        '当前报告、Notebook、候选、拒绝记录、截图和实现快照另存；没有重启用户 API／Worker、访问云数据库或调用真实模型。','',
        '## 证据入口','',
        '- ../composed_v13_followup_replay_20261126/ 为原始重放。',
        '- 根目录 migration_system/docs/verification/2026-11-26_followup_v13/ 为 RED、同版回归与快照。',
        '- 同级 summary.json、results.json、standalone.json 和 analysis.ipynb。',''])
    report='\n'.join(lines)
    for name,value in (('summary.json',summary),('results.json',results),('standalone.json',standalone),('REPORT.md',report)):write_once(OUTPUT/name,value)
    cells=[{'id':'v13-followup-report','cell_type':'markdown','metadata':{},'source':report},
        {'id':'v13-followup-summary','cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
         'source':"import json\nfrom pathlib import Path\nname='composed_v13_followup_review_20261126'\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] if p.name==name and (p/'summary.json').exists())\nsummary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nsummary"},
        {'id':'v13-followup-details','cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
         'source':"results=json.loads((base/'results.json').read_text(encoding='utf-8'))\n[(r['component'],r['effective_passed'],r['effective_codes']) for r in results]"}]
    for c in cells:
        if c['cell_type']=='code':ast.parse(c['source'])
    write_once(OUTPUT/'analysis.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{},'cells':cells})
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':main()
