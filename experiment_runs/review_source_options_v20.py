"""Executed checkpoint: completed evidence separated from the final running core."""
import ast,contextlib,io,json
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding


def main():
    dest=RUNS/'source_options_v20_review_20261129'
    if dest.exists():raise ValueError('immutable_output_required')
    paths={
        'v19_tests':ROOT/'migration_system/docs/verification/2026-11-29_full_v19_coordinated/test-results.json',
        'v19_replay':RUNS/'v5_parents_v19_coordinated_full_replay_20261129/summary.json',
        'source_diff':RUNS/'source_parser_v20_differential_20261129/summary.json',
        'extract':RUNS/'source_option_resolution_v20_20261129/green/result.json',
        'validation':RUNS/'source_option_validation_v20_20261129/green/result.json',
        'combined':ROOT/'migration_system/docs/verification/2026-11-29_v20_manifest_test_correction/test-results.json',
        'controls':RUNS/'historical_controls_v20_20261129/summary.json',
        'copy':RUNS/'borrowed_array_copy_v20_verified_20261129/green/result.json',
    }
    payload={name:{'path':p.relative_to(ROOT).as_posix(),'sha256':hashed(p),'value':read(p)} for name,p in paths.items()}
    write_once(dest/'evidence.json',payload)
    sections=[('markdown','# 源选项提取与数组事务校验复盘\n\n真实 v5 仍为 49/70。以下记录分别属于不同代码指纹；离线回放不是新一轮模型生成通过率。MonitoringDashboard 的未知响应没有重发。'),
        ('code',"e=__import__('json').loads((__import__('pathlib').Path(CHECKPOINT)/'evidence.json').read_text(encoding='utf-8'))\nv={k:r['value'] for k,r in e.items()}\nassert v['v19_tests']['successful'] and v['v19_tests']['tests_run']==450\nassert v['v19_replay']['samples']==70 and v['v19_replay']['effective_passed']==55\nassert not v['v19_replay']['historical_pass_now_failed']\nprint({'v19_complete_tests':450,'v19_offline_passed':55,'real_v5_passed_unchanged':49})"),
        ('markdown','TodoList 的导出对象重复定义 methods，实际 JavaScript 使用最后定义；旧提取器却采用首个匹配。模型收到的 SSM 因而遗漏了有效方法，不能将此问题简单归为模型随机。修复只改变解析和源校验的有效选项视图，不修改 Vue、原始源码块或既有 San。San 重复方法检查不放宽；动态键、展开、访问器及有副作用的覆盖仍不猜测。'),
        ('code',"assert v['source_diff']['changed_sources']==['TodoList'] and v['source_diff']['unchanged_sources']==69\nassert v['source_diff']['all_original_source_blocks_preserved']\nfor name in ['extract','validation','copy']:\n assert v[name]['successful'] and v[name]['tests']==5 and not v[name]['real_model_calls']\nassert v['combined']['successful'] and v['combined']['tests_run']==460\nassert v['controls']['witnesses']==124 and v['controls']['ordinary_replay_passed']==122\nassert not v['controls']['new_normalization_regressions']\nprint({'unchanged_parser_sources':69,'expected_changed_source':'TodoList','focused_tests':15,'prior_core_complete_tests':460,'prior_core_historical_replay_passed':122,'historical_witnesses':124})"),
        ('markdown','460 项完整测试初次失败的是复用清单的固定数量：3 个模块已明确升级，字节原样复用数量由 85 改为 82。保留原失败，更新精确的改动模块集合并复测 5 项；其余 455 项属于相同代码与未改测试，不删除行为断言。\n\n124 份历史产物的首次当前质量回放有 122 份经闭环通过，未出现新增规范化回退。另两份旧 MilestoneTimeline 存在“读数组到单次借用别名、立即复制、两次 splice、立即提交”的合法实现，旧事务证明只支持直接复制。新增规则证明该闭合别名链，拒绝外泄、额外引用、副作用、错误索引与错误提交；正确代码保持原字节。首轮测试错误读取不存在的 events 字段，原错误保留；改以固定可信夹具验证事件负载后，再冻结无测试错误的 RED 和 GREEN。\n\n包含数组证明的最终指纹已启动 465 项完整回归及 124 份历史保护复测，尚未收齐，不把上一指纹的通过数冒充当前结果。独立运行也需在最终指纹重测；下一轮真实 70 项尚未提交。'),
    ]
    cells=[];scope={'CHECKPOINT':str(dest)};count=0
    for kind,source in sections:
        cell={'cell_type':kind,'metadata':{},'source':source.splitlines(keepends=True)}
        if kind=='code':
            count+=1;stream=io.StringIO()
            with contextlib.redirect_stdout(stream):exec(compile(ast.parse(source),'<source-options-checkpoint>','exec'),scope)
            cell.update(execution_count=count,outputs=[{'output_type':'stream','name':'stdout','text':stream.getvalue().splitlines(keepends=True)}])
        cells.append(cell)
    write_once(dest/'analysis.ipynb',{'cells':cells,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python'}},'nbformat':4,'nbformat_minor':5})
    write_once(dest/'summary.json',{'scope':'checkpoint_not_current_final_or_real_model_rate','executed_python_ast_cells':count,
        'implementation_sha256':binding(),'script_sha256':hashed(Path(__file__)),'model_calls':0,'cloud_database_access':False,
        'next_real70_submitted':False,'current_final_full_suite_completed':False})
    write_once(dest/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(dest).as_posix()+'\n' for p in sorted(dest.rglob('*')) if p.is_file()))
    print(json.dumps({'checkpoint':dest.name,'executed_python_ast_cells':count,'real_model_calls':0}))


if __name__=='__main__':main()
