"""Evaluate staged owner repairs with the unchanged production evaluator.

No model calls, database writes or historical artifact changes. Reports remain
diagnostic evidence, not production admission or fresh-generation outcomes.
"""
import base64
import json
import subprocess
import sys

from analyze_coverage import read, write_once, hashed
from repair_v7_corpus import DEST, inventory
from run_experiment import write_once as write_bytes
from replay_general_repairs_v3 import PROJECT, ROOT, binding, evaluate
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.stages.normalization import normalize_proposal


def main():
    phase = sys.argv[1]
    if not phase.replace('_', '').isalnum():
        raise ValueError('invalid_phase')
    output = DEST / phase
    if output.exists():
        raise ValueError('immutable_phase_exists')
    rows, historical = inventory()
    implementation = binding()
    staged = {p.relative_to(ROOT).as_posix(): hashed(p)
              for p in (ROOT / 'experiment_runs').glob('v*stage.*') if p.is_file()}
    write_once(output / 'protocol.json', dict(implementation_sha256=implementation,
        staged_sha256=staged, historical_sha256=historical, model_calls=0,
        cloud_database_access=False, production_admission=False))
    settings = load_settings(project_root=PROJECT, environ={})
    runtime = profile(settings)
    results = []
    for name in ('TaskManager', 'MonitoringDashboard'):
        row = next(r for r in rows if r['sample']['id'] == name)
        source = (ROOT / 'experiment_runs' / row['batch'] / row['sample']['frozen_vue']).read_bytes().decode('utf8')
        parent = (DEST / 'full_known_corpus_gate_v88' / name / 'candidate.san').read_bytes().decode('utf8')
        packaged='--packaged' in sys.argv
        module=(PROJECT/'engine/migration_pipeline/utils/owners/artifact.cjs' if packaged
                else ROOT/'experiment_runs/v102_source_bound_owner_assembly_stage.cjs')
        if '--automatic' in sys.argv:
            ssm=read(ROOT/row['folder']/'artifacts/ssm.json')['ssm']
            proposal=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,runtime),
                source,parent,ssm,row['assessment'])
            proposal['landed']=proposal['code']!=parent
        else:
            proc = subprocess.run(['node', str(module)],
                input=json.dumps(dict(source=source, code=parent,repair=packaged)).encode(), capture_output=True,
                timeout=120, cwd=PROJECT)
            if proc.returncode:
                raise RuntimeError('assembly_process_failed')
            proposal = json.loads(proc.stdout)
        write_once(output / name / 'proposal.json', {k: v for k, v in proposal.items() if k != 'code'})
        write_once(output / name / 'candidate.san', proposal['code'])
        if not proposal.get('landed' if packaged else 'eligible'):
            results.append(dict(sample=name, assembly_error=proposal.get('error')))
            continue
        artifact = ROOT / row['folder'] / 'artifacts'
        request = read(artifact / 'request.json')['request']
        ssm = read(artifact / 'ssm.json')['ssm']
        assessment, raw = evaluate(settings, runtime, source, proposal['code'], ssm,
            {k: request[k] for k in ('props', 'actions', 'thresholds')})
        write_once(output / name / 'assessment.json', assessment)
        if raw:
            for side in ('vue', 'san'):
                if raw.get(side, {}).get('png'):
                    write_bytes(output / name / (side + '.png'), base64.b64decode(raw[side].pop('png')))
            write_once(output / name / 'browser.json', raw)
        result = dict(sample=name, dimensions=assessment.get('dimensions'),
            passed=assessment.get('passed'), blocked=assessment.get('blocked'),
            codes=sorted({d['code'] for d in assessment.get('diagnostics', [])}),
            evaluation_input_policy=assessment.get('evaluation_input_policy'))
        results.append(result)
        print(json.dumps(result, ensure_ascii=True), flush=True)
    if (binding() != implementation or inventory()[1] != historical
            or any(hashed(ROOT / p) != sha for p, sha in staged.items())):
        raise ValueError('implementation_or_historical_evidence_changed')
    write_once(output / 'summary.json', dict(results=results, model_calls=0,
        cloud_database_access=False, production_admission=False, historical_evidence_unchanged=True))


if __name__ == '__main__':
    main()
