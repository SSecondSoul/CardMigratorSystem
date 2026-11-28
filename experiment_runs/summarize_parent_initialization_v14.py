"""Close the parent initialization evidence without merging different versions."""
import ast,json
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding
from summarize_followup_v13 import verify

EVIDENCE=RUNS/'parent_initialization_v14_replay_20261126'
TESTS=ROOT/'migration_system/docs/verification/2026-11-26_parent_initialization_v14'
OUTPUT=RUNS/'parent_initialization_v14_review_20261126'


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_review')
    core=binding();protocol=read(EVIDENCE/'protocol.json');tests=read(TESTS/'test-results.json');red=read(TESTS/'red/result.json')
    standalone=read(ROOT/'migration_system/var/refactor-verification/parent_initialization_v14_20261126.json')
    if not tests['successful'] or tests['implementation_sha256']!=core or protocol['implementation_sha256']!=core:
        raise ValueError('fixed_version_test_replay_mismatch')
    if standalone['status']!='standalone_verified' or standalone['actual_cloud_model_calls']!=0 or any(
        standalone['implementation_sha256'].get(k)!=v for k,v in core.items()):raise ValueError('standalone_version_mismatch')
    counts={'replay':verify(EVIDENCE),'focused_tests':verify(TESTS),'prior_v13_review':verify(RUNS/'composed_v13_followup_review_20261126'),
        'v13_syntax_audit':verify(RUNS/'normalization_70_v13_audit_20261126'),'prototype_not_deployed_at_time':verify(RUNS/'parent_initialization_v14_probe_20261126')}
    for root,files in ((RUNS/'composed_v13_followup_replay_20261126',protocol['reference_files_sha256']),
                       (RUNS,protocol['historical_input_sha256'])):
        for name,digest in files.items():
            if hashed(root/name)!=digest:raise ValueError('historical_file_changed:'+name)
    results=[]
    for row in read(EVIDENCE/'results.json'):
        r=dict(row);r['v13_recorded_effective_passed']=r.pop('v8_effective_passed');r.pop('parent_origin',None)
        prefix='baseline'
        for step in r['steps']:
            if step['gate']['accepted'] and step['candidate_sha256']==r['effective_sha256']:prefix='step-'+str(step['number'])
        path=EVIDENCE/r['sample_id']/(prefix+'-browser.json');raw=read(path)
        r.update(runtime_errors=raw['san']['errors'],runtime_warnings=raw['san']['warnings'],
            runtime_capture={'relative_path':str(path.relative_to(RUNS)),'sha256':hashed(path)})
        results.append(r)
    topology=next(r for r in results if r['component']=='TopologyEditor')
    summary=read(EVIDENCE/'summary.json')
    summary.update(date='2026-11-26',current_focused_tests=tests['tests_run'],current_test_modules=len(tests['module_results']),
        tests_successful=True,red_tests=red['tests_run'],red_failures=red['failures'],red_errors=red['errors'],
        prior_v13_full_related_tests=288,different_versions_do_not_sum=True,standalone_verified=True,
        verified_payloads=counts,topology_compile_runtime=topology['effective_dimensions']['compile_runtime'],
        topology_accepted_proposals=sum(s['gate']['accepted'] for s in topology['steps']),
        topology_complete_checks_passed=topology['effective_passed'],whole70_current_passrate='not_measured',
        last_full_corpus_offline={'version':'v9','passed':43,'total':70},real_model_v3_passes=15,first_mixed70_passes=12,
        all_repairs_completed=False,next_paid70_batch_started=False)
    lines=['# 父组件源码初始化恢复结果','',
        '2026-11-26。对源已声明 prop 的 this.prop 残留，允许它进入原有纯初始化恢复证明。实际输出仍替换成按源工厂顺序生成的 San data.get／set；没有直接放行错误读取，也不接纳未知实例属性或副作用。','',
        '## 生产改动','',
        '只修改 bounded_semantics.cjs 中一处初始化资格检查，并更新内置引擎清单的 bundled SHA 与显式演进标签。原 source SHA 和99文件来源关系保留。原源码、Prompt、预算、质量阈值、候选门和生成路线均不变。',
        '检测、最小恢复候选和浏览器源码初始化绑定使用同一现有证明。旧版先因 null 数组崩溃；新版先恢复数组形状及有序浅复制，再重新检查。真实 DOM 的控件路径差异仍保留，不靠隐藏诊断通过。','',
        '## 验证结果','',
        f'- 当前 {tests["tests_run"]} 项、{len(tests["module_results"])} 模块初始化与复用专项通过。旧v13上同样 {red["tests_run"]} 项新增用例有 {red["failures"]} 失败、{red["errors"]} 异常。',
        '- 上一版完整关联回归为288项；不是当前版本同版总数，不能与本次专项相加。后续全量回归仍需统一版本。',
        '- 独立目录真实 AST、持久化 LangGraph、API、前端、下载与浏览器验证通过；模型为明确记录响应替身，真实云调用0，原数据库未更新。',
        f'- 三项冻结重放 {summary["effective_passed"]}/3 完整配置检查通过；TopologyEditor 编译／运行 '+topology['effective_dimensions']['compile_runtime']+'，但整体验证'+('通过' if topology['effective_passed'] else '未通过')+'。',
        '- PlaybackQueue、PasswordStrengthMeter保持通过。TopologyEditor的源纯初始化候选被原门接受，控件位置、生命周期、嵌套写入和结构问题仍记为失败。',
        '- 部署前的内存原型记录独立保留：当时尚无生产规则指纹绑定，候选被拒绝；不把这份原型记录改写成后来的生产接受结果。','',
        '## 尚未完成','',
        '继续生命周期／timer、模板表达式及事件、watch调度、共享记录写回、真实结构与视觉差异。整体通用修复未完成，新的付费70项尚未启动；先统一版本做全量离线回归，再冻结下一批实验配置。',
        '本轮三项结果和上一版六项结果不拼成新70项通过率。完整v9离线43/70、真实v3模型15/70、首次混合配置12/70继续保留；未知模型结果不自动重试。','',
        '## 证据入口','',
        '- ../parent_initialization_v14_replay_20261126/：真实生产重放。',
        '- 根目录 migration_system/docs/verification/2026-11-26_parent_initialization_v14/：RED、当前专项和快照。',
        '- ../parent_initialization_v14_probe_20261126/：修改前内存原型及拒绝记录。',
        '- 同级summary.json、results.json、standalone.json和analysis.ipynb。','']
    report='\n'.join(lines)
    for name,value in (('summary.json',summary),('results.json',results),('standalone.json',standalone),('REPORT.md',report)):write_once(OUTPUT/name,value)
    cells=[{'id':'v14-initialization-report','cell_type':'markdown','metadata':{},'source':report},
        {'id':'v14-initialization-summary','cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
         'source':"import json\nfrom pathlib import Path\nname='parent_initialization_v14_review_20261126'\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] if p.name==name and (p/'summary.json').exists())\nsummary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nsummary"},
        {'id':'v14-initialization-details','cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
         'source':"results=json.loads((base/'results.json').read_text(encoding='utf-8'))\n[(r['component'],r['effective_passed'],r['effective_codes']) for r in results]"}]
    for c in cells:
        if c['cell_type']=='code':ast.parse(c['source'])
    write_once(OUTPUT/'analysis.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{},'cells':cells})
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True),flush=True)


if __name__=='__main__':main()
