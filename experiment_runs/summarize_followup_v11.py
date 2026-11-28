"""Close interrupted v11 reporting from hash-bound files; no model/DB/browser."""
import ast
import json
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding

EVIDENCE=RUNS/'composed_v11_followup_verified_replay_20261120'
TESTS=ROOT/'migration_system/docs/verification/2026-11-20_followup_v11_verified'
OUTPUT=RUNS/'composed_v11_followup_review_20261126'


def verify(root,name='SHA256SUMS.txt'):
    lines=(root/name).read_text(encoding='utf-8').splitlines()
    for digest,relative in (l.split('  ',1) for l in lines):
        if hashed(root/relative)!=digest:raise ValueError('frozen_file_changed:'+relative)
    return len(lines)


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_review_directory')
    protocol=read(EVIDENCE/'protocol.json');tests=read(TESTS/'test-results.json');summary=read(EVIDENCE/'summary.json')
    results=read(EVIDENCE/'results.json');red=read(TESTS/'red/result.json')
    standalone=read(ROOT/'migration_system/var/refactor-verification/composed_v11_verified_20261120.json')
    if not tests['successful'] or tests['implementation_sha256']!=protocol['implementation_sha256'] or binding()!=protocol['implementation_sha256']:
        raise ValueError('fixed_implementation_tests_required')
    if standalone['status']!='standalone_verified' or standalone['actual_cloud_model_calls']!=0 or any(
        standalone['implementation_sha256'].get(k)!=v for k,v in protocol['implementation_sha256'].items()):raise ValueError('standalone_version_mismatch')
    verified={'replay':verify(EVIDENCE),'tests':verify(TESTS)}
    for name,entries in protocol['references'].items():
        for relative,digest in entries.items():
            if hashed(RUNS/name/relative)!=digest:raise ValueError('prior_evidence_changed:'+relative)
    for relative,digest in protocol['historical_input_sha256'].items():
        if hashed(RUNS/relative)!=digest:raise ValueError('historical_file_changed:'+relative)
    stopped={}
    for root in (ROOT/'migration_system/docs/verification/2026-11-20_followup_v11',RUNS/'composed_v11_followup_replay_20261120'):
        stopped[root.name]=verify(root,'STOPPED_SHA256SUMS.txt')
    summary.update(report_verified_date='2026-11-26',evidence_directory_label='20261120',tests_run=tests['tests_run'],
        test_modules=len(tests['module_results']),tests_successful=True,red_tests=red['tests_run'],red_failures=red['failures'],
        red_errors=red['errors'],verified_payloads=verified,stopped_precheck_payloads=stopped,
        standalone_verified=True,full70_current_passrate='not_measured',historical_v9_offline_passes=43,
        historical_real_model_v3_passes=15,historical_mixed_first70_passes=12)
    lines=['# 数组副本校验和子组件字面量绑定修复结果','',
        '2026-11-26核验汇总，保留原证据目录的20261120版本标签。六项冻结产物重放中2项通过，其中PlaybackQueue新增通过，PasswordStrengthMeter保持通过；其余4项失败。未重测其余64项，不推算新的70项通过率。','',
        '## 修复范围','',
        '数组校验区分复制容器与复制记录：只认可声明数组的局部副本、两次移动同一元素、立即写回同一字段的完整用途链。共享记录写入、逃逸、条件／提前／缺失写回、对象展开覆盖、重复字段及已知原生数组覆盖继续拒绝。该规则不改生成代码。',
        '子组件字面量修复要求源码和目标的注册关系、Number／Boolean声明、字面值及完整祖先作用域匹配，将错误字符串参数恢复为San数据绑定。原生HTML、未知表达式、错值、类型捕获和未知循环不猜测转换。最小真实浏览器用例已通过，但实际MonitoringDashboard仍未匹配此规则，不能宣称其height问题已修复。',
        '生成仍为完整SSM＋模型，无整组件规则生成、公开实例代理或组件名白名单。生成／修复Prompt、预算、阈值与候选门未改。','',
        '## 验证结果','',
        f'- 当前实现{tests["tests_run"]}项、{len(tests["module_results"])}模块同版关联回归通过。旧v10实现运行相同新增断言：{red["tests_run"]}项，{red["failures"]}失败、{red["errors"]}异常。',
        '- 独立目录系统运行验证通过，实际内部AST／持久化LangGraph／API／前端／下载／浏览器，模型为明确的记录响应替身；真实云模型调用0，原数据库未更新。',
        '- 初始预检因数组形状证明需收紧而停止；其中一次旧版浏览器测试缺配置，出现基础设施异常。STOPPED、原日志和原实现均保留，不混入最终测试通过数。',
        '- 历史v9完整离线43/70、真实v3模型15/70、首次混合配置12/70均不回写。代表性交互未配置时仍为not_run。','',
        '## 六项重放结果','']
    for r in results:
        gates='；'.join(s['gate']['reason']+('：接受' if s['gate']['accepted'] else '：拒绝并保留父版本') for s in r['steps']) or '无新代码候选'
        lines.extend(['### '+r['component'],'','配置检查'+('通过' if r['effective_passed'] else '未通过')+'。'+gates+'。',
            '保留诊断：'+('、'.join(r['effective_codes']) or '无')+'。',''])
    lines.extend(['## 后续问题','',
        'MonitoringDashboard的真实height字符串仍未命中注册图证明；先检查适用条件，不放松类型校验。TopologyEditor的父初始化、内联子组件初始化、watch和真正嵌套写回仍需后续修复。',
        'MediaReviewStudio的候选新增missing_event_bindings，被普通回退门拒绝；拒绝候选不作有效父版本。TaskManager仍无完整有效产物，不自动重试。','',
        '引擎仍99文件：88份原件、2份既有包装、8份显式演进、1份既有新增共享证明模块。detached_record_semantics.cjs保留原source_sha256，新增演进标签；没有把修改后的规则伪装成未改复用。','',
        '## 证据入口','',
        '- ../composed_v11_followup_verified_replay_20261120/：六项原始截图、有效代码、候选、门禁和诊断。',
        '- migration_system/docs/verification/2026-11-20_followup_v11_verified/：RED／GREEN、当前源码与测试快照。',
        '- 同级summary.json、results.json、standalone.json、analysis.ipynb及SHA256SUMS.txt。',''])
    for name,value in (('summary.json',summary),('results.json',results),('standalone.json',standalone),('REPORT.md','\n'.join(lines))):write_once(OUTPUT/name,value)
    nb={'nbformat':4,'nbformat_minor':5,'metadata':{},'cells':[
        {'id':'v11-followup-report','cell_type':'markdown','metadata':{},'source':'\n'.join(lines)},
        {'id':'v11-followup-results','cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
         'source':"import json\nfrom pathlib import Path\nname='composed_v11_followup_review_20261126'\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] if p.name==name and (p/'summary.json').exists())\nsummary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nsummary"},
        {'id':'v11-followup-failures','cell_type':'code','execution_count':None,'metadata':{},'outputs':[],
         'source':"results=json.loads((base/'results.json').read_text(encoding='utf-8'))\n[(r['component'],r['effective_passed'],r['effective_codes']) for r in results]"}]}
    for c in nb['cells']:
        if c['cell_type']=='code':ast.parse(c['source'])
    write_once(OUTPUT/'analysis.ipynb',nb)
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':main()
