"""Current quality replay of every old pass, including forced normalization.

An already-passing parent cannot hide a new normalizer regression. Unchanged
bytes reuse their fresh baseline; changed candidates get a fresh full assessment.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from analyze_coverage import RUNS,read,write_once,hashed,inside
from replay_general_repairs_v3 import PROJECT,binding,evaluate
import replay_v4_parents_v17 as implementation
from replay_composed_v6 import raw_evidence
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

CATALOG=RUNS/'v1_v5_passing_controls_v18_20261128'


def sealed(folder):
    for line in (folder/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest,relative=line.split('  ',1)
        if hashed(inside(folder/relative,folder))!=digest:
            raise ValueError('sealed_payload_changed')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    parser.add_argument('--cache-v5-replay')
    args=parser.parse_args()
    if any(name and not re.fullmatch(r'[A-Za-z0-9_-]+',name) for name in (args.output,args.cache_v5_replay)):
        raise ValueError('safe_output_names_required')
    output=RUNS/args.output
    if output.exists():
        raise ValueError('immutable_output_required')
    sealed(CATALOG);inputs=read(CATALOG/'input_sha256.json')
    for relative,digest in inputs.items():
        if hashed(inside(RUNS/relative,RUNS))!=digest:
            raise ValueError('historical_input_changed')
    core=binding();settings=load_settings(project_root=PROJECT,environ={});runtime=profile(settings)
    cache=None;cache_rows={};cache_protocol={}
    if args.cache_v5_replay:
        cache=RUNS/args.cache_v5_replay;sealed(cache)
        cache_protocol=read(cache/'protocol.json')
        if cache_protocol['implementation_sha256']!=core or cache_protocol['batch']!='real_system_experiment70_v5_20261128' or read(cache/'summary.json')['samples']!=70:
            raise ValueError('same_core_complete_v5_cache_required')
        cache_rows={r['sample_id']:r for r in read(cache/'results.json')}
    controls=read(CATALOG/'controls.json')
    write_once(output/'protocol.json',{'scope':'all_old_passing_witnesses_fresh_quality_and_forced_syntax_not_model_rate',
        'implementation_sha256':core,'catalog_sha256':hashed(CATALOG/'SHA256SUMS.txt'),
        'witnesses':sum(len(c['passing_witnesses']) for c in controls),'unique_components':len(controls),
        'cache':args.cache_v5_replay,'cache_sha256':hashed(cache/'SHA256SUMS.txt') if cache else None,
        'workers':1,'force_normalization_even_on_current_pass':True,
        'old_result_reclassified':False,'real_model_calls':0,'cloud_database_access':False,
        'unknown_model_calls_resent':False,'script_sha256':hashed(Path(__file__)),
        'helper_sha256':hashed(Path(implementation.__file__)),'browser':runtime['browser']})
    for name in core:
        write_once(output/'implementation'/name,(PROJECT/name).read_bytes().decode('utf-8'))
    rows=[];batches={}
    for control in controls:
        for witness in control['passing_witnesses']:
            batches.setdefault(witness['batch'],[]).append((control,witness))
    for batch_name,entries in batches.items():
        batch=RUNS/batch_name;samples={s['id']:s for s in read(batch/'samples.json')}
        implementation.BATCH=batch
        for control,witness in entries:
            sample=samples[control['sample_id']];dest=output/batch_name/sample['slug']
            source=inside(RUNS/witness['source'],batch).read_bytes().decode('utf-8')
            parent=inside(RUNS/witness['accepted_artifact'],batch).read_bytes().decode('utf-8')
            if sha256(source.encode()).hexdigest()!=control['source_sha256'] or sha256(parent.encode()).hexdigest()!=witness['sha256']:
                raise ValueError('source_parent_identity_mismatch')
            cached=cache_rows.get(sample['id']) if cache and batch_name==cache_protocol['batch'] else None
            try:
                if cached:
                    if cached.get('parent_sha256')!=witness['sha256']:
                        raise ValueError('cache_parent_identity_mismatch')
                    result=dict(cached);before=read(cache/sample['slug']/'baseline-assessment.json')
                    write_once(dest/'cached-result.json',result)
                    write_once(dest/'cached-baseline.json',before)
                else:
                    result=implementation.replay(sample,output/batch_name,settings,runtime)
                    before=read(dest/'baseline-assessment.json')
                normalized=target_syntax(settings,source,parent,normalize=True)
                write_once(dest/'forced-normalization.json',normalized)
                changed=normalized['code']!=parent
                after=before
                if changed:
                    artifact=batch/'samples'/sample['slug']/'artifacts'
                    request=read(artifact/'request.json')['request'];ssm=read(artifact/'ssm.json')['ssm']
                    after,raw=evaluate(settings,runtime,source,normalized['code'],ssm,{k:request[k] for k in ('props','actions','thresholds')})
                    write_once(dest/'forced-candidate.san',normalized['code'])
                    write_once(dest/'forced-assessment.json',after);raw_evidence(dest,'forced',raw)
                row={'batch':batch_name,'sample_id':sample['id'],'component':control['component'],
                    'status':'replayed','cache_used':bool(cached),'parent_sha256':witness['sha256'],
                    'fresh_parent_passed':bool(before.get('passed')),'ordinary_replay_passed':bool(result['effective_passed']),
                    'ordinary_replay_codes':result.get('effective_codes',[]),
                    'forced_changed':changed,'forced_candidate_passed':bool(after.get('passed')),
                    'forced_blocked':after.get('blocked'),'forced_codes':sorted({d['code'] for d in after.get('diagnostics',[])}),
                    'new_normalization_regression':bool(before.get('passed') and not after.get('passed')),
                    'old_pass_now_fail_needs_same_input_old_core_comparison':not bool(before.get('passed'))}
            except Exception as error:
                row={'batch':batch_name,'sample_id':sample['id'],'status':'replay_error',
                    'error_type':type(error).__name__,'error':str(error),'new_normalization_regression':False}
                write_once(dest/'coordinated-error.json',row)
            rows.append(row);write_once(output/'progress'/f'{len(rows):03d}.json',row)
            print(json.dumps({'completed':len(rows),**{k:row.get(k) for k in ('batch','sample_id','status','forced_changed','forced_candidate_passed','new_normalization_regression')}},ensure_ascii=True),flush=True)
    if core!=binding():
        raise ValueError('core_changed_during_historical_protection')
    for relative,digest in inputs.items():
        if hashed(RUNS/relative)!=digest:
            raise ValueError('historical_files_changed_during_protection')
    summary={'scope':'historical_witness_replay_not_pooled_rate','witnesses':len(rows),'unique_components':len(controls),
        'status_counts':dict(Counter(r['status'] for r in rows)),
        'fresh_parent_passed':sum(r.get('fresh_parent_passed',False) for r in rows),
        'ordinary_replay_passed':sum(r.get('ordinary_replay_passed',False) for r in rows),
        'forced_changed':sum(r.get('forced_changed',False) for r in rows),
        'new_normalization_regressions':[{'batch':r['batch'],'sample_id':r['sample_id'],'codes':r.get('forced_codes',[]),'blocked':r.get('forced_blocked')} for r in rows if r['new_normalization_regression']],
        'same_input_old_core_comparisons_needed':[{'batch':r['batch'],'sample_id':r['sample_id'],'codes':r.get('ordinary_replay_codes',[])} for r in rows if r.get('old_pass_now_fail_needs_same_input_old_core_comparison')],
        'historical_files_unchanged':len(inputs),'model_calls':0,'cloud_database_access':False}
    write_once(output/'results.json',rows);write_once(output/'summary.json',summary)
    write_once(output/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(output).as_posix()+'\n' for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True),flush=True)
    return 0 if all(r['status']=='replayed' for r in rows) and not summary['new_normalization_regressions'] else 1


if __name__=='__main__':
    raise SystemExit(main())
