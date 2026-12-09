"""Implicit Vue number conversion belongs to proven DOM writes, not state keys."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
import test_source_bound_owner_assembly_v102 as assembly_helpers
from test_source_model_paths_v104 import compile_models
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

MODULE = PROJECT.parent / 'experiment_runs/v105_native_number_model_stage.mjs'


def pair(root=False):
    field = 'amount' if root else 'form.amount'
    state = 'amount:0' if root else 'form:{amount:0}'
    source = '<template><main><input class="number" type="number" v-model="' + field + '"><input class="text" type="text" v-model="' + field + '"><button class="business" @click="business">set text</button><p>{{describe(' + field + ')}}</p></main></template><script>module.exports={data(){return {' + state + '}},methods:{business(){this.' + field + '="17"},describe(value){return typeof value+":"+String(value)}}}</script>'
    target = '<template><main><input class="number" type="number" value="{=' + field + '=}"><input class="text" type="text" value="{=' + field + '=}"><button class="business" on-click="business">set text</button><p>{{describe(' + field + ')}}</p></main></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {' + state + '}},business(){this.data.set("' + field + '","17")},describe(value){return typeof value+":"+String(value)}})</script>'
    return source, target


class NativeNumberModelTests(unittest.TestCase):
    def test_number_blank_exponent_text_and_business_writes_have_source_value_types(self):
        for root in (False, True):
            with self.subTest(root=root):
                source, target = pair(root)
                case = assembly_helpers.SourceBoundOwnerAssemblyTests()
                raw, proposal = case.check(source, target, [
                    {'name': 'decimal', 'type': 'input', 'selector': '.number', 'value': '12.5'},
                    {'name': 'empty-is-not-zero', 'type': 'input', 'selector': '.number', 'value': ''},
                    {'name': 'exponent', 'type': 'input', 'selector': '.number', 'value': '1e2'},
                    {'name': 'same-path-text-model-stays-string', 'type': 'input', 'selector': '.text', 'value': '19'},
                    {'name': 'business-assignment-stays-string', 'type': 'click', 'selector': '.business'}])
                self.assertIn('string:17', str(raw['san']['snapshots'][-1]['dom']))
                self.assertEqual(proposal['owners'][0]['source_numeric_model_paths'], [['amount']] if root else [['form', 'amount']])

    def test_root_input_component_uses_the_same_native_provenance_rule(self):
        source = '<template><input class="number" type="number" v-model="amount"></template><script>module.exports={data(){return {amount:0}},watch:{amount(value){console.warn("MODEL_TYPE:"+typeof value)}},methods:{reset(){this.amount=0}}}</script>'
        target = '<template><input class="number" type="number" value="{=amount=}"></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {amount:0}},reset(){this.data.set("amount",0)}})</script>'
        proposal = assembly_helpers.assemble(source, target)
        self.assertTrue(proposal['eligible'], proposal.get('error'))
        settings = load_settings(project_root=PROJECT, environ={})
        raw = BrowserEvaluator(settings, profile(settings)).evaluate(source, proposal['code'], {}, [
            {'name': 'root-input-number', 'type': 'input', 'selector': '.number', 'value': '12.5'}])
        for side in ('vue', 'san'):
            self.assertEqual(raw[side]['errors'], [], raw[side]['errors'])
            self.assertEqual([line for line in raw[side]['warnings'] if line.startswith('MODEL_TYPE:')], ['MODEL_TYPE:number'])

    def test_unowned_or_spoofed_nodes_and_nonmodel_calls_do_not_get_coerced(self):
        script = '''(async()=>{const {coerceNativeNumberModel:convert}=await import(require('url').pathToFileURL(process.argv[1]));
const data={},component={nodeType:5,children:[]},binding={name:'value',x:1,expr:{type:4,paths:[{type:1,value:'amount'}]}},
node={nodeType:4,owner:component,scope:data,tagName:'input',el:{type:'number',value:'12.5'},aNode:{props:[binding]}};
const invoke=(option,keys=['amount'],paths=[['amount']])=>convert(component,data,keys,'12.5',option,paths),
option={target:{node,prop:'value'}};const result=[invoke(option)];component.children.push(node);
result.push(invoke(option),invoke(),invoke({target:{node:{...node},prop:'value'}}),invoke({target:{node,prop:'checked'}}),invoke(option,['other']));
process.stdout.write(JSON.stringify(result));})()'''
        proc = subprocess.run(['node', '-e', script, str(MODULE)], capture_output=True, timeout=30, cwd=PROJECT)
        self.assertEqual(proc.returncode, 0, proc.stderr.decode('utf8', 'replace')[:500])
        self.assertEqual(json.loads(proc.stdout), ['12.5', 12.5, '12.5', '12.5', '12.5', '12.5'])

    def test_source_number_input_cannot_borrow_a_text_target_binding(self):
        source, target = pair()
        result = compile_models(source, target.replace('class="number" type="number"', 'class="number" type="text"'))
        self.assertFalse(result['eligible'])
        self.assertEqual(result['error'], 'source_model_target_input_type_mismatch')


if __name__ == '__main__':
    unittest.main()
