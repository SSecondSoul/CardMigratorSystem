"""Production loop placement: native trackby alone is not component identity."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / 'migration_system'
sys.path.insert(0, str(PROJECT / 'src'))
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE = PROJECT / 'browser/source-component-loop.mjs'
SOURCE = '''<template><main><button class="swap" @click="swap">swap</button><div class="grid"><row-card v-for="row in rows" :key="row.id" :item="row"/></div></main></template><script>
const Row={props:{item:Object},computed:{label(){return this.item.id}},methods:{format(value){return value.toString()}},template:`<div class="row"><span>{{label}}</span>:{{format(item.value)}}</div>`};
module.exports={components:{'row-card':Row},data(){return {rows:[{id:1,value:11},{id:2,value:22}]}},methods:{swap(){this.rows.reverse()}}}</script>'''
TARGET = '''<template><main><button class="swap" on-click="swap">swap</button><div class="grid" s-for="row in rows trackby row.id"><row-card key="{=row.id=}" item="{{row}}"/></div></main></template><script>
const san=require('san');const Row=san.defineComponent({dataTypes:{item:san.DataTypes.object},initData(){return {item:null}},computed:{label(){return this.data.get('item.id')}},format(value){return value.toString()},template:`<div class="row"><span>{{label}}</span>:{{format(item.value)}}</div>`});
module.exports=san.defineComponent({components:{'row-card':Row},initData(){return {rows:[{id:1,value:11},{id:2,value:22}]}},swap(){this.data.set('rows',[...this.data.get('rows')].reverse())}})</script>'''


def propose(source, code):
    program = r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8')),api=await import(require('url').pathToFileURL(p.stage).href);
const edits=api.componentLoopPlacementEdits(p.source,p.code,require).sort((a,b)=>b.start-a.start);let code=p.code;
if(edits.some((e,i)=>i&&e.end>edits[i-1].start))throw Error('overlap');
for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({code,changes:edits.map(e=>e.rule),runtime_rule_executed:true}));'''
    result = subprocess.run(['node', '--input-type=commonjs', '-e', '(async()=>{' + program + '})().catch(e=>{console.error(e);process.exitCode=1})'],
        cwd=PROJECT / 'engine', input=json.dumps(dict(stage=str(STAGE), source=source, code=code)),
        text=True, encoding='utf-8', capture_output=True, check=True, timeout=40)
    return json.loads(result.stdout)


def frozen():
    folder = ROOT / 'experiment_runs/generation_repairs_v7_20261201'
    row = next(r for r in json.loads((folder / 'before/corpus.json').read_bytes()) if r['sample']['id'] == 'analytics_dashboard')
    source = (ROOT / 'experiment_runs' / row['batch'] / row['sample']['frozen_vue']).read_text(encoding='utf-8')
    target = (folder / 'frontend_v18_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf-8')
    return source, target


class KeyedStatelessScope(unittest.TestCase):
    def test_pure_stateless_component_relocation_is_idempotent_script_preserving(self):
        result = propose(SOURCE, TARGET)
        self.assertTrue(result['changes'])
        self.assertIn('<row-card s-for="row in rows trackby row.id"', result['code'])
        self.assertNotIn('key="{=', result['code'])
        self.assertEqual(result['code'].split('<script>')[1], TARGET.split('<script>')[1])
        self.assertEqual(propose(SOURCE, result['code'])['changes'], [])

    def test_renamed_component_variables_tags_fields_are_not_special_cased(self):
        source, target = SOURCE, TARGET
        for a, b in [('row-card', 'plain-tile'), ('Row', 'Tile'), ('rows', 'entries'), ('row', 'entry'), ('item', 'payload'), ('label', 'caption')]:
            source, target = source.replace(a, b), target.replace(a, b)
        result = propose(source, target)
        self.assertTrue(result['changes'])
        self.assertIn('<plain-tile s-for="entry in entries trackby entry.id"', result['code'])

    def test_state_data_hooks_watch_refs_inputs_and_external_render_effects_refuse(self):
        controls = [
            (SOURCE.replace('props:{item:Object}', 'data(){return {count:0}},props:{item:Object}'), TARGET),
            (SOURCE, TARGET.replace('return {item:null}', 'return {item:null,count:0}')),
            (SOURCE.replace('props:{item:Object}', 'mounted(){audit()},props:{item:Object}'), TARGET),
            (SOURCE, TARGET.replace('dataTypes:{', 'attached(){audit()},dataTypes:{')),
            (SOURCE.replace('props:{item:Object}', "watch:{item(){audit()}},props:{item:Object}"), TARGET),
            (SOURCE.replace('<div class="row">', '<div ref="node" class="row">'), TARGET),
            (SOURCE, TARGET.replace('<div class="row">', '<div ref="node" class="row">')),
            (SOURCE.replace('<span>{{label}}</span>', '<input :value="label">'), TARGET),
            (SOURCE, TARGET.replace('<span>{{label}}</span>', '<input value="{{label}}">')),
            (SOURCE.replace('<div class="row">', '<div tabindex="0" class="row">'), TARGET),
            (SOURCE, TARGET.replace('<div class="row">', '<div contenteditable="true" class="row">')),
            (SOURCE.replace('return this.item.id', 'audit();return this.item.id'), TARGET),
            (SOURCE, TARGET.replace("return this.data.get('item.id')", "audit();return this.data.get('item.id')")),
            (SOURCE.replace('value.toString()', 'Date.now()'), TARGET),
            (SOURCE, TARGET.replace('value.toString()', 'globalFormat(value)')),
            (SOURCE.replace('props:{item:Object}', 'components:{Extra},props:{item:Object}'), TARGET),
            (SOURCE, TARGET.replace('dataTypes:{', "watch(){},dataTypes:{")),
            (SOURCE.replace('props:{item:Object}', 'props:{item:{type:Object,default(){audit();return {}}}}'), TARGET),
            (SOURCE, TARGET.replace("const san=require('san')", "const san=fakeSan")),
            (SOURCE, TARGET.replace('san.DataTypes.object', 'globalType()')),
            (SOURCE.replace('return this.item.id', 'return this.$refs.item.id'), TARGET),
            (SOURCE.replace('const Row=', 'const originalMath=Math;const Row='), TARGET),
            (SOURCE, TARGET.replace("const san=require('san');", "const san=require('san');const escapedSan=san;")),
            (SOURCE.replace('<row-card v-for=', '<row-card ref="cards" v-for='), TARGET),
            (SOURCE, TARGET.replace('<row-card key=', '<row-card ref="cards" key=')),
            (SOURCE.replace('this.rows.reverse()', "this.$refs.cards;this.rows.reverse()"), TARGET),
            (SOURCE + '<style>.row{overflow:auto;height:20px}</style>', TARGET),
            (SOURCE, TARGET + '<style>.row{animation:spin 1s infinite}</style>'),
            (SOURCE.replace('<row-card v-for=', '<row-card tabindex="0" v-for='), TARGET),
        ]
        for i, (source, target) in enumerate(controls):
            with self.subTest(i=i):
                result = propose(source, target)
                self.assertEqual(result['changes'], [])
                self.assertEqual(result['code'], target)

    def test_actual_frozen_analytics_statcard_is_admitted_without_changing_script(self):
        source, target = frozen()
        result = propose(source, target)
        self.assertTrue(result['changes'])
        self.assertIn('<stat-card s-for="stat in statistics trackby stat.id"', result['code'])
        self.assertEqual(result['code'].split('<script>')[1], target.split('<script>')[1])
        self.assertEqual(propose(source, result['code'])['changes'], [])

    def test_real_browser_reorder_dom_without_local_component_state(self):
        result = propose(SOURCE, TARGET)
        self.assertTrue(result['changes'])
        settings = load_settings(project_root=PROJECT, environ={})
        raw = BrowserEvaluator(settings, profile(settings)).evaluate(SOURCE, result['code'], {}, [
            {'name': 'reorder', 'type': 'click', 'selector': '.swap'},
            {'name': 'reorder_back', 'type': 'click', 'selector': '.swap'}])
        for side in ('vue', 'san'):
            self.assertEqual(raw[side]['errors'], [])
            self.assertEqual(len(raw[side]['snapshots']), 3)
        for a, b in zip(raw['vue']['snapshots'], raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'], b['dom'])['raw_metric']['distance'], 0, json.dumps({'vue':a['dom'],'san':b['dom']},ensure_ascii=False))
        final = str(raw['san']['snapshots'][-1]['dom'])
        self.assertIn('#text:1', final)
        self.assertIn('#text::11', final)

    def test_frozen_actual_statcard_reorder_does_not_add_to_existing_class_difference(self):
        source, target = frozen()
        program = r'''const fs=require('fs'),{parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),traverse=require('@babel/traverse').default,
generate=require('@babel/generator').default,p=JSON.parse(fs.readFileSync(0,'utf8')),out={};
for(const side of ['source','target']){const ast=parser.parse(parse(p[side]).descriptor.script.content,{sourceType:'unambiguous'});
traverse(ast,{VariableDeclarator(path){if(path.node.id.name==='StatCard')out[side]='const '+generate(path.node).code+';';}});}
process.stdout.write(JSON.stringify(out));'''
        extracted = subprocess.run(['node', '-e', program], cwd=PROJECT / 'engine', input=json.dumps(dict(source=source, target=target)),
            text=True, encoding='utf-8', capture_output=True, check=True, timeout=40)
        parts = json.loads(extracted.stdout)
        data = "[{id:1,title:'Visits',value:2500,change:3.2,icon:'V'},{id:2,title:'Sales',value:456,change:-1.5,icon:'S'}]"
        source = '<template><main><button class="swap" @click="swap">swap</button><div class="grid"><stat-card v-for="stat in statistics" :key="stat.id" :title="stat.title" :value="stat.value" :change="stat.change" :icon="stat.icon" :loading="false"/></div></main></template><script>' + parts['source'] + \
            "module.exports={components:{'stat-card':StatCard},data(){return {statistics:" + data + "}},methods:{swap(){this.statistics.reverse()}}}</script>"
        target = '<template><main><button class="swap" on-click="swap">swap</button><div class="grid" s-for="stat in statistics trackby stat.id"><stat-card key="{=stat.id=}" title="{{stat.title}}" value="{{stat.value}}" change="{{stat.change}}" icon="{{stat.icon}}" loading="{{false}}"/></div></main></template><script>' + \
            "const san=require('san');const DataTypes=san.DataTypes;" + parts['target'] + \
            "module.exports=san.defineComponent({components:{'stat-card':StatCard},initData(){return {statistics:" + data + "}},swap(){this.data.set('statistics',[...this.data.get('statistics')].reverse())}})</script>"
        result = propose(source, target)
        self.assertTrue(result['changes'])
        settings = load_settings(project_root=PROJECT, environ={})
        raw = BrowserEvaluator(settings, profile(settings)).evaluate(source, result['code'], {}, [
            {'name': 'reorder', 'type': 'click', 'selector': '.swap'},
            {'name': 'reorder_back', 'type': 'click', 'selector': '.swap'}])
        for side in ('vue', 'san'):
            self.assertEqual(raw[side]['errors'], [])
            self.assertEqual(len(raw[side]['snapshots']), 3)
        # Existing independent defect retained: Target s-class does not apply
        # positive/negative, while Source :class="changeClass" does. Do not
        # rewrite that source or filter those attributes to claim a zero TED.
        # All three raw comparisons retain exactly that two-node discrepancy;
        # wrong card order or duplicated grid adds real additional differences.
        distances = [compare_dom(a['dom'], b['dom'])['raw_metric']['distance']
            for a, b in zip(raw['vue']['snapshots'], raw['san']['snapshots'])]
        self.assertEqual(distances, [2, 2, 2])


class KeyedStatelessProductionDispatch(unittest.TestCase):
    def test_syntax_entrypoint_moves_only_the_proven_stateless_loop(self):
        from card_migration_system.adapters.syntax import target_syntax
        settings=load_settings(project_root=PROJECT,environ={})
        result=target_syntax(settings,SOURCE,TARGET,normalize=True)
        self.assertEqual(result['after']['status'],'pass')
        self.assertIn('source_registered_component_loop_child_stateless_v26',{e['rule'] for e in result['changes']})
        self.assertEqual(target_syntax(settings,SOURCE,result['code'],normalize=True)['code'],result['code'])

    def test_stateful_child_is_not_made_eligible_by_the_real_entrypoint(self):
        from card_migration_system.adapters.syntax import target_syntax
        source=SOURCE.replace('props:{item:Object}','data(){return {count:0}},props:{item:Object}')
        settings=load_settings(project_root=PROJECT,environ={})
        result=target_syntax(settings,source,TARGET,normalize=True)
        self.assertFalse(any('component_loop_child_stateless_v26' in e['rule'] for e in result['changes']))
        self.assertIn('<div class="grid" s-for=',result['code'])


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(KeyedStatelessScope)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())


