"""Current six-case replay, fixed regression suite and preserved historical versions."""
import ast,json
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding

EVIDENCE=RUNS/'composed_v12_followup_replay_20261126'
TESTS=ROOT/'migration_system/docs/verification/2026-11-26_followup_v12'
OUTPUT=RUNS/'composed_v12_followup_review_20261126'


def verify(root):
    lines=(root/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
    for digest,name in (l.split('  ',1) for l in lines):
        if hashed(root/name)!=digest:raise ValueError('frozen_file_changed:'+name)
    return len(lines)


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_review')
    protocol=read(EVIDENCE/'protocol.json');tests=read(TESTS/'test-results.json');red=read(TESTS/'red/result.json')
    rows=read(EVIDENCE/'results.json');summary=read(EVIDENCE/'summary.json')
    standalone=read(ROOT/'migration_system/var/refactor-verification/composed_v12_20261126.json')
    if not tests['successful'] or tests['implementation_sha256']!=protocol['implementation_sha256'] or binding()!=protocol['implementation_sha256']:
        raise ValueError('fixed_implementation_tests_required')
    if standalone['status']!='standalone_verified' or standalone['actual_cloud_model_calls']!=0 or any(
        standalone['implementation_sha256'].get(k)!=v for k,v in binding().items()):raise ValueError('standalone_version_mismatch')
    files={'replay':verify(EVIDENCE),'regressions':verify(TESTS),'previous_v11_review':verify(RUNS/'composed_v11_followup_review_20261126')}
    for root,entries in ((RUNS/'composed_v11_followup_verified_replay_20261120',protocol['reference_files_sha256']),
                         (RUNS,protocol['historical_input_sha256'])):
        for name,digest in entries.items():
            if hashed(root/name)!=digest:raise ValueError('historical_file_changed:'+name)
    # The reused runner has historical v8-named fields. Normalize only the new
    # review records; keep its immutable raw outputs and explicit protocol note.
    results=[]
    for row in rows:
        r=dict(row);r['v11_recorded_effective_passed']=r.pop('v8_effective_passed')
        r['effective_parent_origin']='v11_gate_effective_hash_verified_not_rejected_candidate'
        r['legacy_runner_raw_result']=str((EVIDENCE/r['sample_id']/'result.json').relative_to(RUNS))
        prefix='baseline'
        for step in r['steps']:
            if step['gate']['accepted'] and step['candidate_sha256']==r['effective_sha256']:prefix='step-'+str(step['number'])
        capture=EVIDENCE/r['sample_id']/(prefix+'-browser.json');raw=read(capture)
        r['runtime_capture']={'relative_path':str(capture.relative_to(RUNS)),'sha256':hashed(capture)}
        r['runtime_errors']=raw['san']['errors'];r['runtime_warnings']=raw['san']['warnings']
        r.pop('parent_origin',None);results.append(r)
    summary.update(date='2026-11-26',tests_run=tests['tests_run'],test_modules=len(tests['module_results']),
        tests_successful=True,red_tests=red['tests_run'],red_failures=red['failures'],red_errors=red['errors'],
        verified_payloads=files,standalone_verified=True,full70_current_passrate='not_measured',
        last_full_corpus_offline={'version':'v9','passed':43,'total':70},real_model_v3_passes=15,
        first_mixed70_passes=12,normalization_rules_added=['array_form_component_literal_props','source_absent_true_native_root_condition'])
    monitoring=next(r for r in results if r['component']=='MonitoringDashboard')
    accepted=[s for s in monitoring['steps'] if s['gate']['accepted']]
    summary['monitoring_accepted_proposals']=len(accepted)
    summary['monitoring_runtime_error_count']=len(monitoring['runtime_errors'])
    summary['monitoring_runtime_warning_count']=len(monitoring['runtime_warnings'])
    lines=['# 数组形式参数声明和冗余根条件修复结果','',
        '2026-11-26。补齐合法Vue数组形式props的字面量绑定支持，并局部移除源码没有的恒真根条件。保留数字／布尔类型和严格作用域比较，不直接放行错误字符串。','',
        '## 六项冻结重放','',
        f'- 完整配置检查通过{summary["effective_passed"]}/6；相对v11新增通过：'+('、'.join(summary['newly_passing']) or '无')+'。',
        '- 选中样本中原通过现未通过：'+('、'.join(summary['selected_previous_pass_now_failed']) or '无')+'。',
        f'- MonitoringDashboard提出{len(monitoring["steps"])}次候选，接受{len(accepted)}次；具体错误及拒绝候选均保留，不能把局部类型修复当成整组件通过。',
        f'- MonitoringDashboard当前浏览器错误{len(monitoring["runtime_errors"])}条、警告{len(monitoring["runtime_warnings"])}条；即使类型报错消失，SVG等警告仍会使编译／运行维度失败，不改判通过。',
        '- 本轮不重测其余64项，不推算新70项通过率。完整v9离线仍43/70，真实v3模型仍15/70，首次混合配置仍12/70。代表性交互未配置时仍为not_run。','',
        '## 通用修复','',
        'Vue支持数组形式的props声明。本规则只接纳元素是不重复字符串的数组；源码中的数字／布尔字面量给出传入值的类型，目标注册关系、对应参数、DataTypes、常量值及祖先作用域仍须被证明。数组展开、重复或非字符串声明、未声明参数、错值与动态表达式不猜测。',
        '目标单一原生根元素多出的s-if="true"先做真实模板修复：源无相关条件、无循环／分支链、根标签及归属明确才删除。false、变量条件、源拥有条件、多根或兄弟else仍保留。修复后重新走普通作用域证明；没有给DOM／AST比较加忽略项。',
        '仅修改既有browser/attribute-syntax.mjs。生成仍为完整SSM＋模型；没有整组件规则生成、公开实例代理、组件特判、预算／阈值／Prompt或候选门修改。','',
        '## 验证','',
        f'- 当前同版{tests["tests_run"]}项、{len(tests["module_results"])}模块关联回归通过。相同6项新增测试在冻结v11上{red["failures"]}失败、{red["errors"]}异常，RED保留。',
        '- 独立目录实际AST／持久化LangGraph／API／前端／下载／浏览器验证通过。模型为明确的记录响应替身，真实云调用0、原数据库未更新。',
        '- 六项浏览器结果均为本版本新捕获；原v11、v10及历史文件哈希核验通过。没有重启用户API／Worker。','',
        '## 逐项结果','']
    for r in results:
        lines.extend(['### '+r['component'],'',
            '完整配置检查'+('通过' if r['effective_passed'] else '未通过')+'。诊断：'+('、'.join(r['effective_codes']) or '无')+'。',
            '编译／运行：'+r['effective_dimensions']['compile_runtime']+'；浏览器错误'+str(len(r['runtime_errors']))+'条，警告'+str(len(r['runtime_warnings']))+'条。'+('警告示例：'+r['runtime_warnings'][0] if r['runtime_warnings'] else ''),
            '候选门：'+('；'.join(s['gate']['reason']+('：接受' if s['gate']['accepted'] else '：拒绝并保留父版本') for s in r['steps']) or '无新代码候选')+'。',''])
    lines.extend(['## 后续','',
        '继续内联子组件初始化、父组件初始化恢复、watch、真正共享记录写入和事件迁移。新增诊断可能是此前运行错误遮蔽的问题，按实际候选门记录，不能仅删除诊断或反复付费试跑。',
        'TaskManager仍无完整有效产物，不自动重试。所有既有结果继续按版本分别保留。','',
        '## 证据入口','',
        '- ../composed_v12_followup_replay_20261126/：原始候选、门禁、新截图、有效代码和实现快照。',
        '- migration_system/docs/verification/2026-11-26_followup_v12/：旧版RED、当前同版回归、测试和实现快照。',
        '- 同级summary.json、results.json、standalone.json与analysis.ipynb。',''])
    for name,value in (('summary.json',summary),('results.json',results),('standalone.json',standalone),('REPORT.md','\n'.join(lines))):write_once(OUTPUT/name,value)
    nb={'nbformat':4,'nbformat_minor':5,'metadata':{},'cells':[
        {'id':'v12-followup-report','cell_type':'markdown','metadata':{},'source':'\n'.join(lines)},
        {'id':'v12-followup-summary','cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
         'source':"import json\nfrom pathlib import Path\nname='composed_v12_followup_review_20261126'\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] if p.name==name and (p/'summary.json').exists())\nsummary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nsummary"},
        {'id':'v12-followup-details','cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
         'source':"results=json.loads((base/'results.json').read_text(encoding='utf-8'))\n[(r['component'],r['effective_passed'],r['effective_codes']) for r in results]"}]}
    for c in nb['cells']:
        if c['cell_type']=='code':ast.parse(c['source'])
    write_once(OUTPUT/'analysis.ipynb',nb)
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':main()
