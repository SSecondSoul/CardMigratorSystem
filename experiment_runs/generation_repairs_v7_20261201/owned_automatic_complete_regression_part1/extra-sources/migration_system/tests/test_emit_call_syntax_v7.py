"""Only missing delimiters of complete source-owned emit calls may be added."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax

SOURCE='''<template><b>{{published}}</b></template><script>module.exports={data(){return {list:[],published:false}},computed:{rows(){return this.list}},methods:{assign(key,value){this[key]=value},send(name,payload){this.$emit(name,payload)},publish(){this.assign('published',true);this.send('publish',this.rows.map(row=>({id:row.id,total:row.total})))},next(){return 1}}}</script>'''
GOOD='''<template><b>{{published}}</b></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {list:[],published:false}},assign(key,value){this.data.set(key,value)},send(name,payload){this.fire(name,payload)},publish(){this.data.set('published',true);this.fire('publish',this.data.get('rows').map(row=>({id:row.id,total:row.total})))},next(){return 1},computed:{rows(){return this.data.get('list')}}})</script>'''
BROKEN=GOOD.replace('total:row.total})))','total:row.total}))')


class EmitCallSyntaxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_source_complete_emit_caller_recovers_only_missing_parenthesis(self):
        for name in ['publish','release']:
            result=target_syntax(self.settings,SOURCE.replace('publish',name),BROKEN.replace('publish',name),normalize=True)
            self.assertEqual(result['after']['status'],'pass',result)
            self.assertEqual(result['code'],GOOD.replace('publish',name))
            self.assertTrue(all(x['replacement']==')' for x in result['changes']))

    def test_wrong_event_payload_write_and_effectful_source_forwarder_are_not_guessed(self):
        for source,code in [(SOURCE,BROKEN.replace("fire('publish'","fire('other'")),
            (SOURCE,BROKEN.replace('total:row.total','total:0')),
            (SOURCE,BROKEN.replace("set('published',true)","set('published',false)")),
            (SOURCE.replace('this.$emit(name,payload)','this.$emit(name,payload);this.list.push(payload)'),BROKEN),
            (SOURCE.replace('this.$emit(name,payload)','return this.$emit(name,payload)'),BROKEN),
            (SOURCE.replace('next(){','replace(){this.send=other},next(){'),BROKEN),
            (SOURCE.replace('next(){','alias(){return this.send},next(){'),BROKEN),
            (SOURCE,BROKEN.replace('this.fire(name,payload)','this.fire(name,payload);this.fire("audit",payload)'))]:
            result=target_syntax(self.settings,source,code,normalize=True)
            self.assertEqual(result['after']['status'],'fail')


if __name__=='__main__':unittest.main()
