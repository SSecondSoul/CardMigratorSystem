"""Retain raw paired-RNG evidence using frozen v81 code and untouched Date."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from analyze_coverage import read, hashed, write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT, SYSTEM, write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal
from card_migration_system.adapters.ssm import _environment
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile, browser_executable
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.stages.evaluation import assess


def main():
    out = DEST / 'random_only_real_components_v86_probe'
    if out.exists():
        raise ValueError('immutable_probe_exists')
    core = binding()
    stage = ROOT / 'experiment_runs/v86_random_only_eval_stage.mjs'
    stage_hash = hashed(stage)
    settings = load_settings(project_root=SYSTEM, environ={})
    browser = profile(settings)['browser']
    rows = read(DEST / 'before/corpus.json')
    seeds = [123456789, 0, 4294967295]
    selected = {}
    for sample in ('analytics_dashboard', 'MonitoringDashboard'):
        row = next(r for r in rows if r['sample']['id'] == sample)
        source_path = ROOT / 'experiment_runs' / row['batch'] / row['sample']['frozen_vue']
        target_path = DEST / 'full_known_corpus_gate_v81' / sample / 'candidate.san'
        artifact = ROOT / row['folder'] / 'artifacts'
        selected[sample] = dict(source_path=source_path, target_path=target_path, artifact=artifact)
    write_once(out / 'protocol.json', {
        'implementation_sha256': core, 'stage_sha256': stage_hash,
        'probe_sha256': hashed(Path(__file__)), 'seeds': seeds,
        'inputs': {name: {k: hashed(v) for k, v in item.items() if k != 'artifact'}
                   for name, item in selected.items()},
        'policy': 'paired_prng_native_time_stage_v86', 'date_or_timers_replaced': False,
        'source_or_target_rewritten': False, 'raw_differences_retained': True,
        'model_calls': 0, 'cloud_database_access': False, 'production_admission': False})
    results = []
    for sample, item in selected.items():
        source = item['source_path'].read_text(encoding='utf8')
        code = item['target_path'].read_text(encoding='utf8')
        spec = read(item['artifact'] / 'request.json')['request']
        ssm = read(item['artifact'] / 'ssm.json')['ssm']
        static = read(DEST / 'full_known_corpus_gate_v81' / sample / 'static.json')
        for seed in seeds:
            request = dict(repository=str(settings.repository_root), project=str(SYSTEM),
                source=source, code=code, props=spec['props'], actions=spec['actions'],
                browser=browser, executable=browser_executable(browser), action='evaluate',
                paired_runtime_inputs={'seed': seed})
            proc = subprocess.run(['node', str(stage)], input=json.dumps(request).encode(),
                capture_output=True, timeout=120, cwd=SYSTEM, env=_environment())
            raw = json.loads(proc.stdout)
            if proc.returncode or raw.get('status') != 'completed':
                raise ValueError('paired_rng_probe_failed:' + str(raw.get('error')))
            observed = assess(static, raw, spec['actions'], spec['thresholds'], ssm)
            compared = compare_dom(raw['vue']['snapshots'][0]['dom'],
                raw['san']['snapshots'][0]['dom'], raw.get('comparison_policy'))
            folder = out / sample / str(seed)
            for side in ('vue', 'san'):
                write_bytes(folder / (side + '.png'), base64.b64decode(raw[side].pop('png')))
            heatmap = raw['image'].pop('heatmap', None)
            if heatmap:
                write_bytes(folder / 'heatmap.png', base64.b64decode(heatmap.split(',')[-1]))
            write_once(folder / 'browser.json', raw)
            write_once(folder / 'dom-comparison.json', compared)
            write_once(folder / 'assessment.json', observed)
            result = dict(sample=sample, seed=seed, raw_dom=compared['raw_metric'],
                dom=compared['metric'], image=raw['image'],
                errors={side: raw[side]['errors'] for side in ('vue', 'san')},
                source_string_sha256=sha256(source.encode()).hexdigest(),
                target_string_sha256=sha256(code.encode()).hexdigest(),
                runtime_inputs={side: raw[side]['runtime_inputs'] for side in ('vue', 'san')},
                dimensions=observed['dimensions'], configured_checks_passed=observed['passed'],
                production_pass_claimed=False)
            results.append(result)
            print(json.dumps(result, ensure_ascii=True), flush=True)
    if core != binding() or stage_hash != hashed(stage):
        raise ValueError('implementation_changed')
    if any(hashed(ROOT / name) != digest for name, digest in read(DEST / 'before/input_sha256.json').items()):
        raise ValueError('originals_changed')
    write_once(out / 'summary.json', dict(results=results, originals_unchanged=True,
        production_admission=False, new70_started=False, model_calls=0, cloud_database_access=False,
        limits=['RNG is an explicit controlled evaluation input, not a generation repair.',
                'Independent native times and all raw DOM/image differences remain.',
                'No static watch or shared-record diagnostic is waived.']))
    seal(out)


if __name__ == '__main__':
    main()
