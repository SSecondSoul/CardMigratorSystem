"""Missing init call delimiter; bootstrap guards are preserved, not certified."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax

SOURCE='''<template><b>{{entries.length}}</b></template><script>module.exports={props:{seed:{type:Array,default:()=>[]}},data(){return {entries:[]}},created(){this.assign('entries',this.seed.map(row=>Object.assign({},row,{done:false})))},methods:{assign(key,value){this[key]=value}}}</script>'''
GOOD='''<template><b>{{entries.length}}</b></template><script>const san=require('san');const DataTypes=san.DataTypes;module.exports=san.defineComponent({dataTypes:{seed:DataTypes.array},initData(){return {entries:[],seed:[]}},inited(){const seed=this.data.get('seed')||[];this.data.set('entries',seed.map(row=>Object.assign({},row,{done:false})))},assign(key,value){this.data.set(key,value)}})</script>'''
BROKEN=GOOD.replace('{done:false})))','{done:false}))')


class CreatedCallSyntaxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_only_missing_source_owned_array_initialization_call_close_is_inserted(self):
        for field in ['seed','inputs']:
            r=target_syntax(self.settings,SOURCE.replace('seed',field),BROKEN.replace('seed',field),normalize=True)
            self.assertEqual(r['after']['status'],'pass',r)
            self.assertEqual(r['code'],GOOD.replace('seed',field))
            self.assertIn('source_owned_created_call_closing_parenthesis_v7',str(r['changes']))
            self.assertIn('||[]',r['code'])

    def test_changed_payload_root_unknown_alias_type_and_shadowed_builtin_remain_unproven(self):
        for source,code in [(SOURCE,BROKEN.replace('done:false','done:true')),
            (SOURCE,BROKEN.replace("set('entries'","set('other'")),
            (SOURCE,BROKEN.replace("this.data.get('seed')||[]",'outside()')),
            (SOURCE.replace('type:Array','type:Object'),BROKEN),
            (SOURCE.replace('module.exports=', 'const Array=outside;module.exports='),BROKEN),
            (SOURCE,BROKEN.replace('inited(){','inited(){this.fire("extra");')),
            (SOURCE,BROKEN.replace('const san=','const Object=outside;const san='))]:
            r=target_syntax(self.settings,source,code,normalize=True)
            self.assertNotIn('source_owned_created_call_closing_parenthesis_v7',str(r['changes']))


if __name__=='__main__':unittest.main()
