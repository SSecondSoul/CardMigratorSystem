"""Composition of complete source-owned callers, not setter-name heuristics."""
import unittest
from test_semantic_comparison_v1 import inspect

SOURCE = '''<template><div>{{draft.label}} {{rows.length}}</div></template><script>
export default {data(){return {draft:{label:''},rows:[],dirty:false}},methods:{
assignState(key,value){this[key]=value},send(name,payload){this.$emit(name,payload)},
edit(field,event){this.assignState('draft',Object.assign({},this.draft,{[field]:event.target.value}))},
remove(id){const next=this.rows.filter(item=>item.id!==id);this.assignState('rows',next);this.assignState('dirty',true);this.notify(next)},
notify(rows){this.send('change',rows)}}}</script>'''
TARGET = '''<template><div>{{draft.label}} {{rows.length}}</div></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {draft:{label:''},rows:[],dirty:false}},
assignState(key,value){this.data.set(key,value)},send(name,payload){this.fire(name,payload)},
edit(field,event){this.assignState('draft',Object.assign({},this.data.get('draft'),{[field]:event.target.value}))},
remove(id){const next=this.data.get('rows').filter(item=>item.id!==id);this.assignState('rows',next);this.assignState('dirty',true);this.notify(next)},
notify(rows){this.fire('change',rows)}})</script>'''


class InternalCallCompositionTests(unittest.TestCase):
    def test_single_expression_if_braces_do_not_prevent_complete_caller_proof(self):
        source=SOURCE.replace("edit(field,event){this.assignState", "edit(field,event){if(field)this.assignState")
        code=TARGET.replace("edit(field,event){this.assignState('draft',Object.assign({},this.data.get('draft'),{[field]:event.target.value}))}",
            "edit(field,event){if(field){this.assignState('draft',Object.assign({},this.data.get('draft'),{[field]:event.target.value}))}}")
        result=inspect(source,code,True)
        self.assertIn('normalized_complete_source_internal_callers_v7',result['changes'])
        self.assertNotIn("this.assignState('draft'",result['code'])

    def test_inspection_only_is_read_only_and_retains_unrepaired_findings(self):
        result = inspect(SOURCE, TARGET, False)
        self.assertEqual(result['code'], TARGET)
        self.assertEqual(result['changes'], [])
        self.assertIn('source_record_update_not_landed', [x['code'] for x in result['findings']])

    def test_literal_record_caller_normalizes_then_existing_contract_proves_it(self):
        repaired = inspect(SOURCE, TARGET, True)
        self.assertIn('normalized_complete_source_internal_callers_v7', repaired['changes'])
        checked = inspect(SOURCE, repaired['code'])
        self.assertNotIn('source_record_update_not_landed', [x['code'] for x in checked['findings']])
        self.assertEqual(inspect(SOURCE, repaired['code'], True)['code'], repaired['code'])

    def test_native_filter_caller_preserves_notify_and_all_flag_writes(self):
        repaired = inspect(SOURCE, TARGET, True)
        checked = inspect(SOURCE, repaired['code'])
        self.assertNotIn('source_filter_method_not_landed', [x['code'] for x in checked['findings']])
        self.assertIn('this.notify(next)', repaired['code'])
        self.assertIn('dirty', repaired['code'])

    def test_extra_setter_side_effect_is_not_erased(self):
        code = TARGET.replace('this.data.set(key,value)', 'this.data.set(key,value);this.fire("audit",value)')
        result = inspect(SOURCE, code, True)
        self.assertNotIn('normalized_complete_source_internal_callers_v7', result['changes'])
        self.assertIn('this.fire("audit",value)', result['code'])

    def test_changed_caller_value_is_not_certified_by_indirection_normalization(self):
        code = TARGET.replace('{[field]:event.target.value}', '{[field]:"wrong"}')
        result = inspect(SOURCE, code, True)
        first=(result.get('composition') or {}).get('steps',[{'changes':result['changes']}])[0]
        self.assertNotIn('normalized_complete_source_internal_caller_v7:edit',first['changes'])
        if '"wrong"' in result['code']:
            self.assertIn('source_record_update_not_landed',[x['code'] for x in inspect(SOURCE,result['code'])['findings']])
        else:
            # A separate, pre-existing whole-source caller repair may fix the
            # actual wrong value. It must be recorded, not accepted as equal.
            self.assertIn('restored_source_internal_setter_caller_bodies',result['changes'])
            self.assertIn('event.target.value',result['code'])
            self.assertNotIn('source_record_update_not_landed',[x['code'] for x in inspect(SOURCE,result['code'])['findings']])

    def test_helper_result_used_as_value_is_not_rewritten(self):
        source = SOURCE.replace("this.assignState('draft',Object.assign({},this.draft,{[field]:event.target.value}))", "return this.assignState('draft',Object.assign({},this.draft,{[field]:event.target.value}))")
        code = TARGET.replace("this.assignState('draft',Object.assign({},this.data.get('draft'),{[field]:event.target.value}))", "return this.assignState('draft',Object.assign({},this.data.get('draft'),{[field]:event.target.value}))")
        result = inspect(source, code, True)
        self.assertIn("return this.assignState('draft'", result['code'])

    def test_unknown_caller_key_is_not_inferred(self):
        source = SOURCE.replace("this.assignState('draft',", 'this.assignState(field,')
        code = TARGET.replace("this.assignState('draft',", 'this.assignState(field,')
        result = inspect(source, code, True)
        self.assertIn('this.assignState(field,', result['code'])

    def test_inlined_notification_with_extra_effect_does_not_pass_filter_contract(self):
        code = TARGET.replace("notify(rows){this.fire('change',rows)}", "notify(rows){this.fire('change',rows);this.fire('audit',rows)}")
        result = inspect(SOURCE, code, True)
        self.assertIn('source_filter_method_not_landed', [x['code'] for x in inspect(SOURCE, result['code'])['findings']])

    def test_internally_replaced_setter_is_not_lowered(self):
        code = TARGET.replace('notify(rows){', 'replace(){this.assignState=function(){}},notify(rows){')
        result = inspect(SOURCE, code, True)
        self.assertNotIn('normalized_complete_source_internal_callers_v7', result['changes'])

    def test_escaped_setter_alias_is_not_lowered(self):
        code = TARGET.replace('notify(rows){', 'alias(){return this.assignState},notify(rows){')
        result = inspect(SOURCE, code, True)
        self.assertNotIn('normalized_complete_source_internal_callers_v7', result['changes'])


if __name__ == '__main__':
    unittest.main()
