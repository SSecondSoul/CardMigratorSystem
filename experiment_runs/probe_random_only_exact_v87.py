"""Byte-exact frozen inputs; fixed longer initial wait, no component rewrites."""
import base64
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
    out = DEST / 'random_only_exact_components_v87_probe'
    if out.exists():
        raise ValueError('immutable_probe_exists')
    core = binding()
    stage = ROOT / 'experiment_runs/v86_random_only_eval_stage.mjs'
    settings = load_settings(project_root=SYSTEM, environ={})
    browser = {**profile(settings)['browser'], 'settle_ms': 1500}
    rows = read(DEST / 'before/corpus.json')
    samples = ('analytics_dashboard', 'MonitoringDashboard')
    seeds = [123456789, 0, 4294967295]
    inputs = {}
    for sample in samples:
        row = next(r for r in rows if r['sample']['id'] == sample)
        source = ROOT / 'experiment_runs' / row['batch'] / row['sample']['frozen_vue']
        target = DEST / 'full_known_corpus_gate_v81' / sample / 'candidate.san'
        inputs[sample] = {'source': hashed(source), 'target': hashed(target)}
    write_once(out / 'protocol.json', dict(implementation_sha256=core, stage_sha256=hashed(stage),
        probe_sha256=hashed(Path(__file__)), inputs=inputs, seeds=seeds, browser=browser,
        source_and_target_bytes_preserved=True, universal_newline_translation=False,
        old_v86_retained=True, old_v86_limit='text-mode reads normalized CRLF and invalidated exact Source-bound CSS witnesses',
        production_admission=False, model_calls=0, cloud_database_access=False))
    results = []
    for sample in samples:
        row = next(r for r in rows if r['sample']['id'] == sample)
        source = (ROOT / 'experiment_runs' / row['batch'] / row['sample']['frozen_vue']).read_bytes().decode('utf8')
        code = (DEST / 'full_known_corpus_gate_v81' / sample / 'candidate.san').read_bytes().decode('utf8')
        artifact = ROOT / row['folder'] / 'artifacts'
        spec = read(artifact / 'request.json')['request']
        ssm = read(artifact / 'ssm.json')['ssm']
        static = read(DEST / 'full_known_corpus_gate_v81' / sample / 'static.json')
        for seed in seeds:
            request = dict(repository=str(settings.repository_root), project=str(SYSTEM), source=source, code=code,
                props=spec['props'], actions=spec['actions'], browser=browser,
                executable=browser_executable(browser), action='evaluate', paired_runtime_inputs={'seed': seed})
            proc = subprocess.run(['node', str(stage)], input=json.dumps(request).encode(), capture_output=True,
                timeout=120, cwd=SYSTEM, env=_environment())
            raw = json.loads(proc.stdout)
            if proc.returncode or raw.get('status') != 'completed':
                raise ValueError('probe_failed:' + str(raw.get('error')))
            observed = assess(static, raw, spec['actions'], spec['thresholds'], ssm)
            compared = compare_dom(raw['vue']['snapshots'][0]['dom'], raw['san']['snapshots'][0]['dom'], raw.get('comparison_policy'))
            folder = out / sample / str(seed)
            for side in ('vue', 'san'):
                write_bytes(folder / (side + '.png'), base64.b64decode(raw[side].pop('png')))
            heatmap = raw['image'].pop('heatmap', None)
            if heatmap:
                write_bytes(folder / 'heatmap.png', base64.b64decode(heatmap.split(',')[-1]))
            write_once(folder / 'browser.json', raw)
            write_once(folder / 'dom-comparison.json', compared)
            write_once(folder / 'assessment.json', observed)
            result = dict(sample=sample, seed=seed, raw_dom=compared['raw_metric'], image=raw['image'],
                dimensions=observed['dimensions'], structure=observed['structure_ted'],
                configured_checks_passed=observed['passed'], production_pass_claimed=False,
                runtime_inputs={side: raw[side]['runtime_inputs'] for side in ('vue', 'san')})
            results.append(result)
            print(json.dumps(result, ensure_ascii=True), flush=True)
    if core != binding() or any(hashed(ROOT / name) != digest for name, digest in read(DEST / 'before/input_sha256.json').items()):
        raise ValueError('originals_or_implementation_changed')
    write_once(out / 'summary.json', dict(results=results, originals_unchanged=True, production_admission=False,
        model_calls=0, cloud_database_access=False, new70_started=False,
        limits=['Paired RNG with native independent clocks; no time differences are masked.',
                '1500ms is an explicit configured observation time, not arbitrary asynchronous completion proof.',
                'No Source-bound semantic or watch diagnostic is waived.']))
    seal(out)


if __name__ == '__main__':
    main()
