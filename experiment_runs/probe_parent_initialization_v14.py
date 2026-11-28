"""Test a proposed analyzer guard in memory without changing the live engine."""
import io,json,subprocess,sys,unittest
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding,evaluate,PROJECT
from replay_composed_v6 import raw_evidence
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.evaluation import candidate_decision

OUTPUT=RUNS/'parent_initialization_v14_probe_20261126'
ANALYZER=PROJECT/'engine/migration_pipeline/utils/bounded_semantics.cjs'
SCRIPT=Path(__file__).with_suffix('.cjs')


def inspect(source,code,repair=False):
    p=subprocess.run(['node',str(SCRIPT),str(ANALYZER),'--proposed'],
        input=json.dumps({'vue':source,'code':code,'repair':repair}).encode(),capture_output=True,timeout=30,check=True)
    r=json.loads(p.stdout)
    if r.get('error'):raise ValueError(r['error'])
    return r


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_probe')
    core=binding()
    write_once(OUTPUT/'protocol.json',{'scope':'in_memory_analyzer_prototype_NOT_production_activation_or_new_generation',
        'production_mutated':False,'model_calls':0,'cloud_database_access':False,'implementation_sha256':core,
        'script_sha256':hashed(Path(__file__)),'prototype_script_sha256':hashed(SCRIPT),
        'tests_sha256':hashed(PROJECT/'tests/test_raw_prop_initialization_v14.py')})
    sys.path.insert(0,str(PROJECT/'tests'))
    import test_raw_prop_initialization_v14 as tests
    tests.inspect=inspect
    log=io.StringIO();r=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(tests))
    write_once(OUTPUT/'test-log.txt',log.getvalue())
    write_once(OUTPUT/'test-results.json',{'tests_run':r.testsRun,'failures':len(r.failures),'errors':len(r.errors)})
    if not r.wasSuccessful():raise ValueError('prototype_regressions_failed')
    row=next(p['new'] for p in read(RUNS/'analysis_v3_vs_first70_20261119/pairs.json') if p['component']=='TopologyEditor')
    report_folder=(RUNS/row['report']).parent
    source=next((RUNS/row['batch']/'inputs'/report_folder.name).glob('*.vue'))
    if hashed(source)!=row['source_sha256']:raise ValueError('source_hash_mismatch')
    source=source.read_text(encoding='utf-8')
    prior=RUNS/'composed_v13_followup_replay_20261126'/row['sample_id']
    parent=(prior/'effective.san').read_text(encoding='utf-8')
    if __import__('hashlib').sha256(parent.encode()).hexdigest()!=read(prior/'result.json')['effective_sha256']:raise ValueError('parent_hash_mismatch')
    candidate=inspect(source,parent,True)
    write_once(OUTPUT/'parent.san',parent);write_once(OUTPUT/'proposal.san',candidate['code'])
    write_once(OUTPUT/'proposer.json',{k:v for k,v in candidate.items() if k!='code'})
    request=read(report_folder/'artifacts/request.json')['request'];spec={k:request[k] for k in ('props','actions','thresholds')}
    ssm=read(report_folder/'artifacts/ssm.json')['ssm'];settings=load_settings(project_root=PROJECT,environ={});runtime=profile(settings)
    before,raw=evaluate(settings,runtime,source,parent,ssm,spec);raw_evidence(OUTPUT,'baseline',raw)
    after,raw=evaluate(settings,runtime,source,candidate['code'],ssm,spec);raw_evidence(OUTPUT,'proposal',raw)
    write_once(OUTPUT/'baseline-assessment.json',before);write_once(OUTPUT/'proposal-assessment.json',after)
    summary={'scope':'in_memory_prototype_not_deployed','model_calls':0,'cloud_database_access':False,'tests':r.testsRun,
        'changes':candidate['changes'],'gate':candidate_decision(before,after),
        'before_dimensions':before.get('dimensions'),'after_dimensions':after.get('dimensions'),
        'remaining_codes':sorted({d['code'] for d in after.get('diagnostics',[])})}
    if binding()!=core:raise ValueError('production_changed_during_probe')
    write_once(OUTPUT/'summary.json',summary)
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True),flush=True)


if __name__=='__main__':main()
