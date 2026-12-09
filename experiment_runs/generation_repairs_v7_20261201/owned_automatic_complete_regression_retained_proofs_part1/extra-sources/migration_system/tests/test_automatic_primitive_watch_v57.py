"""Automatic field selection is Source-owned, not a component whitelist."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_primitive_watch_registration_staging_v43 import SOURCE,TARGET
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom


def propose(source,code):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage));process.stdout.write(JSON.stringify(api.automaticPrimitivePlan(p.source,p.code,require)));})().catch(e=>{console.error(e);process.exitCode=1});'''
    proc=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code,
        'stage':str(PROJECT.parent/'experiment_runs/v57_automatic_primitive_watch_stage.mjs')}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(proc.stdout)


class AutomaticPrimitiveWatchTests(unittest.TestCase):
    def test_source_dependencies_are_selected_without_any_extra_configuration(self):
        result=propose(SOURCE,TARGET)
        self.assertTrue(result['eligible'],result.get('reason'))
        self.assertFalse(result['production_admission'])
        self.assertFalse(result['user_component_configuration_required'])
        self.assertTrue(result['full_source_render_dependency_shape_proven'])
        self.assertEqual(result['dependencies']['render_fields'],['a','b','eventText','events'])

    def test_conditional_only_dependency_cannot_be_silently_added_to_publication_set(self):
        source=SOURCE.replace('{{a}}|{{b}}|{{eventText}}','{{a}}|{{b}}|{{a ? eventText : ""}}')
        result=propose(source,TARGET)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['reason'],'conditional_render_dependency_not_proven')

    def test_actual_owner_theme_and_view_obligations_do_not_waive_other_dom_defects(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v54_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        plan=propose(source,code)
        self.assertTrue(plan['eligible'],plan.get('reason'))
        self.assertFalse(plan['production_admission'])
        self.assertNotIn('dataCache',plan['dependencies']['render_fields'])
        self.assertNotIn('eventHistory',plan['dependencies']['render_fields'])
        settings=load_settings(project_root=PROJECT,environ={})
        runtime=profile(settings)
        # This actual Source has 800ms startup loaders. Click only after its
        # own loading overlay has settled; do not change production sampling.
        runtime['browser']['settle_ms']=1200
        # The watch proposal owns only the parent's registration and committed
        # conditions, not the already-generated child class/style/range code.
        self.assertEqual(code.split('<script>',1)[1].split('module.exports=')[0],
                         plan['code'].split('<script>',1)[1].split('module.exports=')[0])
        # Fixture-only equal providers: the actual Source generates its own
        # random curves and wall-clock activity text on each fresh page. Those
        # independent values are not evidence about watcher correctness.
        injection='''(()=>{const NativeDate=Date,instant=1700000000000;function FixedDate(...args){if(new.target)return args.length?new NativeDate(...args):new NativeDate(instant);return new NativeDate(instant).toString()}Object.setPrototypeOf(FixedDate,NativeDate);FixedDate.prototype=NativeDate.prototype;FixedDate.now=()=>instant;globalThis.Date=FixedDate;Math.random=()=>0.375})();'''
        captured_source=source.replace('<script>','<script>'+injection,1)
        captured_target=plan['code'].replace('<script>','<script>'+injection,1)
        self.assertNotEqual(captured_source,source)
        self.assertNotEqual(captured_target,plan['code'])
        raw=BrowserEvaluator(settings,runtime).evaluate(captured_source,captured_target,{},[
            {'name':'dark-theme','type':'click','selector':'.theme-toggle'},
            {'name':'compact-view','type':'click','selector':'.view-toggle'},
            {'name':'light-theme','type':'click','selector':'.theme-toggle'},
            {'name':'expanded-view','type':'click','selector':'.view-toggle'},
        ])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
            self.assertEqual(len(raw[side]['snapshots']),5)
        def classes(snapshot):
            # Read the captured DOM, not an inferred component boolean or a
            # rewritten screenshot. Styles records deliberately contain no attrs.
            nodes=[snapshot['dom']]
            while nodes:
                row=nodes.pop(0)
                value=row.get('attributes',{}).get('class','')
                if 'analytics-dashboard' in value:return value
                nodes.extend(row.get('children',[]))
            return None
        self.assertEqual([classes(s) for s in raw['vue']['snapshots']],['analytics-dashboard',
            'analytics-dashboard dark-mode','analytics-dashboard dark-mode compact',
            'analytics-dashboard compact','analytics-dashboard'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(classes(a),classes(b),a['name'])
            self.assertIsNotNone(classes(a),a['name'])
            # Retain the full raw mismatch: the original candidate has missing
            # SVG grid nodes and ignored child classes/styles. A successful
            # watcher observation must not relabel those as full equivalence.
            self.assertGreater(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])


if __name__=='__main__':unittest.main()
