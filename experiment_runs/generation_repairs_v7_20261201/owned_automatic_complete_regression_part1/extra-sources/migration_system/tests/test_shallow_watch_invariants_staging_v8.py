"""Observation proofs must cover writes, not merely callback spelling."""
import unittest
from test_shallow_watch_source_plan_staging_v7 import SOURCE, TARGET, plan


class ShallowWatchObservationInvariantTests(unittest.TestCase):
    def test_primitive_state_invariant_is_reported_without_public_api_claim(self):
        result=plan(SOURCE,TARGET)
        self.assertTrue(result['eligible'],result)
        self.assertEqual(result['observation']['contract'],'source_internal_primitive_shallow_watch_v1')
        self.assertFalse(result['observation']['arbitrary_external_calls_proven'])
        self.assertEqual(len(result['observation']['writes']),1)
        for expression in ['this.value + 1', "true ? 3 : 'x'", '!this.value']:
            source=SOURCE.replace("assign('value',1)","assign('value',"+expression+")")
            code=TARGET.replace("set('value',1)","set('value',"+expression.replace('this.value',"this.data.get('value')")+")")
            self.assertTrue(plan(source,code)['eligible'],expression)

    def test_object_unknown_key_nested_mutation_and_instance_escape_are_not_admitted(self):
        bad_sources=[
            SOURCE.replace("assign('value',1)","assign('value',{})"),
            SOURCE.replace("assign('value',1)","assign('value',this.flag)"),
            SOURCE.replace("assign('value',1)","assign(key,1)"),
            SOURCE.replace("assign('value',1)","this.value.nested=1"),
            SOURCE.replace("assign('value',1)","Object.assign(this,{value:{}})"),
            SOURCE.replace("assign('value',1)","const setter=this.assign;setter('value',{})"),
            SOURCE.replace('created(){','mounted(){this.flag=true},created(){'),
            SOURCE.replace('data(){','updated(){this.flag=true},data(){'),
            SOURCE.replace('module.exports=',"const Promise=other;module.exports=")]
        for source in bad_sources:
            self.assertFalse(plan(source,TARGET)['eligible'],source)

    def test_native_event_value_requires_closed_source_event_owner(self):
        source=SOURCE.replace('<b>','<select @change="change"><option>x</option></select><b>').replace(
            "created(){this.assign('value',1)},",'').replace('methods:{',
            "methods:{change(event){this.assign('value',event.target.value)},")
        code=TARGET.replace("this.data.set('value',1);",'')
        result=plan(source,code)
        self.assertTrue(result['eligible'],result)
        for wrong in [source.replace('select @change','widget @change').replace('</select>','</widget>'),
            source.replace('change(event){','change(event){event={target:{value:{}}};'),
            source.replace('methods:{','methods:{external(event){this.change(event)},'),
            source.replace('event.target.value','event.target.unknown')]:
            self.assertFalse(plan(wrong,code)['eligible'],wrong)

    def test_target_watch_escape_or_store_rebinding_cannot_get_scheduler_repair(self):
        for code in [TARGET.replace('inited(){','inited(){const escaped=this.watch;'),
            TARGET.replace('inited(){','inited(){this.data=other;'),
            TARGET.replace('inited(){','inited(){this.data.set=other;'),
            TARGET.replace('inited(){','inited(){this.assign=other;')]:
            self.assertFalse(plan(SOURCE,code,True)['eligible'],code)


if __name__=='__main__':unittest.main()
