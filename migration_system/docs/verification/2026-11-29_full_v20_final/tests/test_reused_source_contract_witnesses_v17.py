"""Reused pre-refactor source-contract witnesses against the bundled engine.

These are generic fixtures from the earlier source child/native drag/render
dependency/parent watch/record closure tests, not a migration-rate measurement.
All fixtures are local: no imports or runtime reads from the old project tree.
"""
import json,subprocess,unittest
from test_modular_system import PROJECT


def pair(source,target):
    return ('<template><main/></template><script>'+target+'</script><style>.keep{color:red}</style>',
            '<template><main/></template><script>'+source+'</script>')


def inspect(module,code,source,repair=False):
    process=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils'/(module+'.cjs'))],
        input=json.dumps({'vue':source,'code':code,'repair':repair}).encode(),capture_output=True,timeout=30,check=True)
    value=json.loads(process.stdout)
    if value.get('error'):raise AssertionError(value)
    return value


def native_drag():
    source="""const Item={props:['enabled','position'],template:`<article @dragstart="begin">row</article>`,
methods:{begin(event){if(!this.enabled)return;event.dataTransfer.setData('text/plain',this.position);
event.dataTransfer.effectAllowed='move';this.$emit('chosen',this.position);}}};export default {components:{Item}};"""
    target="""const san=require('san');const Item=san.defineComponent({template:`<article on-dragstart="begin">row</article>`,
dataTypes:{enabled:san.DataTypes.bool,position:san.DataTypes.number},initData(){return {enabled:false,position:0}},
begin(){if(!this.data.get('enabled'))return;const index=this.data.get('position');this.fire('chosen',index)},keep(){return 1}});
module.exports=san.defineComponent({components:{item:Item}});"""
    return pair(source,target)


def child_factory():
    source="""const Editor={props:['record'],template:`<section>{{draft.title}}</section>`,
data(){return {draft:this.buildDraft(this.record)}},watch:{record:{handler(value){this.draft=this.buildDraft(value)}}},
methods:{buildDraft(record){return record?{...record,tags:[...(record.tags||[])]}:{title:'',tags:[]}}}};export default {components:{Editor}};"""
    target="""const san=require('san');const Editor=san.defineComponent({template:`<section>{{draft.title}}</section>`,
dataTypes:{record:san.DataTypes.object},initData(){return {record:null,draft:{}}},
computed:{buildDraft(){return (record)=>{if(record){return {...record,tags:[...(record.tags||[])]}}else{return {title:'',tags:[]}}}}},
inited(){const record=this.data.get('record');this.data.set('draft',this.computed.buildDraft(record))},
watch(){this.watch('record',(next)=>{this.data.set('draft',this.computed.buildDraft(next))})},keep(){return 1}});
module.exports=san.defineComponent({components:{editor:Editor,Editor},initData(){return {}}});"""
    return pair(source,target)


def parent_watch():
    data="{rows:[],count:0,key:'cache'}"
    source="""export default {data(){return DATA},watch:{rows:{deep:true,handler(){this.tally();this.save()}}},
mounted(){this.load()},beforeDestroy(){this.save()},methods:{load(){this.rows=[{title:'sample'}]},
tally(){this.count=this.rows.length},save(){this.count=this.rows.length}}};""".replace('DATA',data)
    target="""const san=require('san');module.exports=san.defineComponent({initData(){return DATA},inited(){},
attached(){this.load();this.watch('rows',()=>{this.tally();this.save()},{deep:true})},disposed(){this.save()},
load(){this.data.set('rows',[{title:'sample'}])},tally(){this.data.set('count',this.data.get('rows').length)},
save(){this.data.set('count',this.data.get('rows').length)}});""".replace('DATA',data)
    return pair(source,target)


def render_dependency():
    source="""<template><section><strong>{{total(mode)}}</strong></section></template><script>export default {
data(){return {rows:[{done:false},{done:true}],flag:false,mode:'open'}},methods:{
total(mode){if(mode==='all')return this.rows.length;return this.rows.filter(row=>this.keep(row)).length},
keep(row){return this.flag?row.done:!row.done},other(){return this.total('all')}}}</script>"""
    target="""<template><section><strong>{{total(mode)}}</strong></section></template><script>const san=require('san');
module.exports=san.defineComponent({initData(){return {rows:[{done:false},{done:true}],flag:false,mode:'open'}},
total(mode){const rows=this.data.get('rows');if(mode==='all')return rows.length;return rows.filter(row=>this.keep(row)).length},
keep(row){return this.data.get('flag')?row.done:!row.done},other(){return this.total('all')}})</script><style>.keep{color:red}</style>"""
    return target,source


CLONE="""function clone(obj){if(obj===null||typeof obj!=='object')return obj;if(Array.isArray(obj))return obj.map(clone);
const result={};for(let key in obj){if(obj.hasOwnProperty(key)){result[key]=clone(obj[key])}}return result} """


def record_update():
    data="{record:{label:'old',count:1,nested:{tag:7}}}"
    value="field==='count'?Number(event.target.value)||0:event.target.value"
    source="export default {data(){return "+data+"},methods:{setValue(key,value){this[key]=value},update(field,event){this.setValue('record',Object.assign({},this.record,{[field]:"+value+"}))}}}"
    target='const san=require("san");'+CLONE+"module.exports=san.defineComponent({initData(){return "+data+"},update(field,event){const record=this.data.get('record');const value="+value+";const next=clone(record);next[field]=value;this.data.set('record',next)}})"
    return pair(source,target)


class ReusedSourceContractWitnessTests(unittest.TestCase):
    def restored(self,module,fixture,change,issues,expected_template=None):
        code,source=fixture();before=inspect(module,code,source)
        self.assertEqual(before['code'],code)
        self.assertTrue(set(issues)&{r['code'] for r in before['findings']})
        result=inspect(module,code,source,True)
        self.assertIn(change,result['changes'])
        after=inspect(module,result['code'],source)
        self.assertFalse(set(issues)&{r['code'] for r in after['findings']},after)
        self.assertEqual(inspect(module,result['code'],source,True)['code'],result['code'])
        self.assertEqual(result['code'].split('<script>')[0],
            code.split('<script>')[0] if expected_template is None else expected_template)
        self.assertEqual(result['code'].split('</script>')[1],code.split('</script>')[1])
        return result

    def test_native_drag_full_source_contract_is_still_restored(self):
        self.restored('source_native_drag_semantics',native_drag,'restored_source_native_drag_transfer_contract',
            ['source_native_drag_not_landed'])

    def test_native_drag_extra_effect_is_not_overwritten(self):
        code,source=native_drag();code=code.replace('begin(){','begin(){this.extra();')
        self.assertEqual(inspect('source_native_drag_semantics',code,source,True)['code'],code)

    def test_child_factory_first_props_and_shallow_watch_are_still_restored(self):
        self.restored('source_child_initialization_semantics',child_factory,
            'restored_source_child_factory_initialization_and_watch',
            ['source_child_factory_not_landed','source_child_watch_not_landed'])

    def test_child_unknown_factory_effect_is_not_guessed(self):
        code,source=child_factory();source=source.replace('buildDraft(record){','buildDraft(record){outside();')
        self.assertEqual(inspect('source_child_initialization_semantics',code,source,True)['code'],code)

    def test_closed_readonly_render_dag_preserves_public_signature(self):
        result=self.restored('source_render_dependency_semantics',render_dependency,
            'explicit_source_readonly_render_dependency_graph',['source_render_dependency_not_landed'],
            '<template><section><strong>{{__sourceDependency_total(mode,flag,rows)}}</strong></section></template>')
        self.assertIn("other(){return this.total('all')}",result['code'])

    def test_render_dependency_state_mutation_is_not_a_readonly_graph(self):
        code,source=render_dependency();source=source.replace('keep(row){','keep(row){this.flag=true;')
        self.assertEqual(inspect('source_render_dependency_semantics',code,source,True)['code'],code)

    def test_parent_default_async_group_is_still_ordered_and_disposed(self):
        result=self.restored('source_parent_watch_semantics',parent_watch,
            'restored_source_parent_async_watch_group',['source_parent_watch_not_landed'])
        self.assertIn('Promise.resolve().then(flush)',result['code'])
        self.assertIn('this.__sourceParentWatchDispose_v1()',result['code'])

    def test_parent_unknown_effect_and_unsupported_watch_options_are_preserved(self):
        code,source=parent_watch()
        for changed in (code.replace('this.load();','this.extra();this.load();'),):
            self.assertEqual(inspect('source_parent_watch_semantics',changed,source,True)['code'],changed)
        self.assertEqual(inspect('source_parent_watch_semantics',code,source.replace('deep:true','deep:true,immediate:true'),True)['code'],code)

    def test_literal_record_copy_restores_source_sharing_not_deep_clone(self):
        self.restored('bounded_semantics',record_update,'restored_source_literal_record_update',['source_record_update_not_landed'])

    def test_record_unknown_copy_helper_is_not_replaced(self):
        code,source=record_update();code=code.replace(CLONE,'function clone(obj){return obj} ')
        result=inspect('bounded_semantics',code,source,True)
        self.assertNotIn('restored_source_literal_record_update',result['changes'])
        self.assertIn('source_record_update_not_landed',{r['code'] for r in result['findings']})


if __name__=='__main__':unittest.main()
