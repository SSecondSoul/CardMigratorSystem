import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import vm from 'node:vm'
import {loadProposal, require, repository, applyEdits} from './v23_monitoring_startup_literal_placeholder_stage.mjs'

const {baseline,staged}=await loadProposal()
const parser=require('@babel/parser'),{parse}=require('@vue/compiler-sfc')
const {registered,same}=require('./migration_pipeline/utils/source_render_call_semantics.cjs')
const {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
const source=(extra='')=>`<template><edit-panel :config="config" /></template><script>
const SourceChild={props:['config'],data(){return {draft:{...this.config},busy:false}},template:'<div>{{draft.value}}</div>'${extra}};
module.exports={components:{'edit-panel':SourceChild}};
</script>`
const target=(draft="{value:5,nested:{visible:false}}",extra='')=>`<template><edit-panel config="{{config}}" /></template><script>
const san=require('san');const TargetChild=san.defineComponent({dataTypes:{config:san.DataTypes.object},initData(){return {config:{},draft:${draft},busy:true}},template:'<div>{{draft.value}}</div>'${extra}});
module.exports=san.defineComponent({components:{'edit-panel':TargetChild},template:'<div></div>'});
</script>`
const repair=(s,c)=>applyEdits(c,staged(s,c,require))
const child=(code,tag='edit-panel')=>{
  const script=parse(code).descriptor.script.content
  const module={exports:{}}
  vm.runInNewContext(script,{require,module,console})
  return module.exports.prototype.components[tag]
}

test('nonempty pure literal placeholder reaches the existing source-copy repair',()=>{
  const s=source(),c=target()
  assert.equal(baseline(s,c,require).length,0)
  const edits=staged(s,c,require)
  assert.equal(edits.length,2)
  assert.ok(edits.every(e=>e.rule==='source_registered_child_shallow_prop_initialization_v1'))
  const repaired=applyEdits(c,edits)
  assert.equal(parse(repaired).descriptor.template.content,parse(c).descriptor.template.content)
  assert.match(repaired,/inited\(\)/)
  assert.equal(staged(s,repaired,require).length,0,'second pass is inert')
  parser.parse(parse(repaired).descriptor.script.content,{sourceType:'unambiguous'})
})

test('real San creation receives arbitrary prop values and makes a single shallow copy',()=>{
  const C=child(repair(source(),target()))
  const config={value:77,nested:{visible:true},extra:'caller-owned'}
  const component=new C({data:{config}})
  const draft=component.data.get('draft')
  assert.equal(draft.value,77)
  assert.equal(draft.extra,'caller-owned')
  assert.notEqual(draft,config)
  assert.equal(draft.nested,config.nested,'source spread is shallow')
  assert.equal(component.data.get('busy'),true,'unrelated existing defaults remain untouched')
  component.data.set('config',{value:99})
  assert.equal(component.data.get('draft').value,77,'source data() has no watcher')
  component.dispose()
})

for(const [label,value] of [
  ['call','derive()'],['spread','{...cache}'],['getter','{get value(){return 5}}'],
  ['computed key','{[key]:5}'],['unsafe key',"{'__proto__':{value:5}}"],
  ['array','[5]'],['scalar','5']
])test(`does not newly accept ${label} placeholder`,()=>{
  assert.equal(staged(source(),target(value),require).length,0)
})

for(const [label,s,c] of [
  ['source watch',source(',watch:{config(){}}'),target()],
  ['source computed',source(',computed:{current(){return this.draft.value}}'),target()],
  ['source early hook',source(',created(){this.consume(this.draft)}'),target()],
  ['target computed',source(),target(undefined,",computed:{current(){return this.data.get('draft').value}}")],
  ['target watch option',source(),target(undefined,',watch:{config(){}}')],
  ['target nonempty inited',source(),target(undefined,",inited(){this.data.set('busy',false)}")],
  ['target beforeInit',source(),target(undefined,',beforeInit(){}')],
  ['source data/method collision',source(',methods:{draft(){}}'),target()],
  ['source mixin',source(',mixins:[shared]'),target()]
])test(`preserves refusal for ${label}`,()=>assert.equal(staged(s,c,require).length,0))

test('existing empty placeholder behavior still uses the same rule',()=>{
  const s=source(),c=target('{}')
  assert.deepEqual(staged(s,c,require),baseline(s,c,require))
})

test('frozen real-generation candidate proves the missed SettingsForm initialization',async()=>{
  const frozenSource=new URL('experiment_runs/real_system_experiment70_v6_20261130/inputs/048_MonitoringDashboard/MonitoringDashboard.vue',repository)
  const candidate=new URL('experiment_runs/generation_repairs_v7_20261201/frontend_v21_remaining_three/MonitoringDashboard/candidate.san',repository)
  const s=await fs.readFile(frozenSource,'utf8'),c=await fs.readFile(candidate,'utf8')
  assert.equal(baseline(s,c,require).length,0)
  const edits=staged(s,c,require)
  assert.equal(edits.length,2)
  const repaired=applyEdits(c,edits)
  assert.equal(parse(repaired).descriptor.template.content,parse(c).descriptor.template.content)
  assert.equal(parse(repaired).descriptor.styles[0].content,parse(c).descriptor.styles[0].content)
  const beforeAst=parser.parse(parse(c).descriptor.script.content,{sourceType:'unambiguous'})
  const afterAst=parser.parse(parse(repaired).descriptor.script.content,{sourceType:'unambiguous'})
  assert.ok(same(parentOf(beforeAst),parentOf(afterAst)),'parent options, methods and startup remain unchanged')
  const beforeChild=registered(beforeAst,parentOf(beforeAst),'settings-form',true).object
  const afterChild=registered(afterAst,parentOf(afterAst),'settings-form',true).object
  const preserved=o=>({...o,properties:o.properties.filter(p=>!['initData','inited'].includes(key(p)))})
  assert.ok(same(preserved(beforeChild),preserved(afterChild)),'child templates, schema, events and methods remain unchanged')
  const C=child(repaired,'settings-form')
  const settings={refreshInterval:23,alertThreshold:67,logRetention:'30',autoRefresh:false,desktopNotifications:true}
  const component=new C({data:{settings}})
  assert.equal(component.data.get('localSettings').refreshInterval,23)
  assert.equal(component.data.get('localSettings').alertThreshold,67)
  assert.equal(component.data.get('localSettings').autoRefresh,false)
  assert.notEqual(component.data.get('localSettings'),settings)
  assert.equal(staged(s,repaired,require).length,0)
  component.dispose()
})
