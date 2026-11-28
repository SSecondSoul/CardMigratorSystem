"""Freeze complete v4 failure coverage before the next general repair cycle."""
import json
from collections import Counter
from pathlib import Path
from analyze_coverage import RUNS,collect,diagnostic_family,hashed,write_once

BATCH='real_system_experiment70_v4_20261127'
OUTPUT=RUNS/'v4_failure_catalog_v17_20261127'


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_catalog')
    rows,details,inputs,stats,protocols=collect(batches=(BATCH,))
    if len(rows)!=70 or stats[0]['status']!='completed':raise ValueError('complete_v4_required')
    cases=[];codes={}
    for row in rows:
        report=details[row['run_key']]['report'];assessment=report.get('assessment') or {}
        case={**row,'diagnostics':assessment.get('diagnostics',[]),
            'repair_candidates':report.get('state',{}).get('decisions',[]),
            'final_artifact':report.get('final_artifact'),
            'review_scope':'passing_control' if row['passed'] else 'requires_root_cause_and_generic_fix_or_explicit_boundary'}
        cases.append(case)
        if row['passed']:continue
        for code in row['final_diagnostic_codes']:
            group=codes.setdefault(code,{'code':code,'family':diagnostic_family(code),'samples':[],
                'status':'unresolved_pending_root_proof','component_name_specific_production_patch_allowed':False})
            group['samples'].append(row['sample_id'])
    for relative,expected in inputs.items():
        if hashed(RUNS/relative)!=expected:raise ValueError('v4_evidence_changed')
    summary={'scope':'complete_v4_development_failure_coverage_not_new_model_results',
        'cases':len(cases),'passing_controls':sum(r['passed'] for r in rows),
        'not_passed_or_review':sum(not r['passed'] for r in rows),
        'distinct_diagnostic_codes':len(codes),'diagnostic_families':dict(Counter(v['family'] for v in codes.values())),
        'stop_reasons':stats[0]['stop_reasons'],'all_failures_included':True,
        'infrastructure_and_unknown_are_separate_from_plain_component_failures':True,
        'actual_model_calls':0,'cloud_database_access':False,'historical_results_unchanged':True,
        'frozen_v4_binding':protocols[BATCH]['binding'],'script_sha256':hashed(Path(__file__))}
    write_once(OUTPUT/'summary.json',summary);write_once(OUTPUT/'cases.json',cases)
    write_once(OUTPUT/'coverage.json',list(codes.values()));write_once(OUTPUT/'input_sha256.json',inputs)
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':main()
