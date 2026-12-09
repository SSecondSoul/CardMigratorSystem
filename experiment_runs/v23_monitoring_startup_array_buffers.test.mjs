import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import vm from 'node:vm'
import {analyzeStartupArrayBuffers} from './v23_monitoring_startup_array_buffers_stage.mjs'
import {require,repository,applyEdits} from './v23_monitoring_startup_literal_placeholder_stage.mjs'

const {parse}=require('@vue/compiler-sfc')
const source=(reset=false)=>`<template><div/></template><script>module.exports={data(){return {items:[]}},methods:{build(){${reset?'this.items=[];':''}for(let i=0;i<3;i++){this.items.push({time:Date.now(),score:Math.floor(Math.random()*100)})}this.items.sort((a,b)=>b.score-a.score)}}};</script>`
const target=(seed='[]')=>`<template><div/></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {items:[]}},build(){const pending=${seed};for(let i=0;i<3;i++){pending.push({time:Date.now(),score:Math.floor(Math.random()*100)})}pending.sort((a,b)=>b.score-a.score);this.data.set('items',pending)}});</script>`
const analyze=(s=source(),c=target())=>analyzeStartupArrayBuffers(s,c,require)

test('append source requires existing prefix in a detached local buffer',()=>{
  const result=analyze()
  assert.equal(result.proofs.length,1)
  assert.equal(result.proofs[0].content_projection_complete,false)
  assert.equal(result.edits.length,1)
  assert.equal(result.edits[0].replacement,'[...this.data.get("items")]')
  const fixed=applyEdits(target(),result.edits),after=analyze(source(),fixed)
  assert.equal(after.edits.length,0)
  assert.equal(after.findings.filter(x=>x.code==='source_array_buffer_seed_not_landed').length,0)
  assert.equal(after.proofs[0].content_projection_complete,true)
  assert.equal(after.proofs[0].identity_and_observer_complete,false)
  assert.ok(after.findings.some(x=>x.code==='source_array_identity_observer_unproven'))
  assert.equal(parse(fixed).descriptor.template.content,parse(target()).descriptor.template.content)
})

test('reset source correctly starts a detached buffer empty',()=>{
  const result=analyze(source(true),target())
  assert.equal(result.edits.length,0)
  assert.equal(result.proofs[0].content_projection_complete,true)
  assert.equal(result.proofs[0].source_modes.items,'reset')
})

test('statement push and spread+set preserve scoped content and native-call order',()=>{
  const s=source().replace('this.items.sort((a,b)=>b.score-a.score)','')
  const c=target().replace('const pending=[];','').replace('pending.push({time:Date.now(),score:Math.floor(Math.random()*100)})',"this.data.set('items',[...this.data.get('items'),{time:Date.now(),score:Math.floor(Math.random()*100)}])").replace("pending.sort((a,b)=>b.score-a.score);this.data.set('items',pending)",'')
  const result=analyze(s,c)
  assert.equal(result.edits.length,0)
  assert.equal(result.proofs[0].content_projection_complete,true)
  assert.deepEqual(result.proofs[0].buffer_fields,[])
})

for(const [label,s,c,reason] of [
  ['source reset but target preserves prefix',source(true),target("[...this.data.get('items')]"),'buffer_preserves_items_source_resets'],
  ['changed pushed value',source(),target().replace('Math.random()*100','Math.random()*99'),'whole_array_method_body_not_closed'],
  ['buffer escapes',source(),target().replace("this.data.set('items',pending)","inspect(pending);this.data.set('items',pending)"),'buffer_escape_or_unknown_reference'],
  ['commit crosses following effect',source(),target().replace("this.data.set('items',pending)","this.data.set('items',pending);this.notify()"),'commit_crosses_following_effect'],
  ['source array watch',source().replace('methods:{',"watch:{items(){observer()}},methods:{"),target(),'source_array_watch_observer'],
  ['target array watch',source(),target().replace('build(){',"inited(){this.watch('items',()=>{})},build(){"),'dynamic_or_field_watch_observer'],
  ['dynamic watch',source(),target().replace('build(){',"inited(){this.watch(key,()=>{})},build(){"),'dynamic_or_field_watch_observer'],
  ['intermediate array read',source().replace('for(let','const count=this.items.length;for(let'),target().replace('for(let','const count=pending.length;for(let'),'buffer_escape_or_unknown_reference'],
  ['unknown call',source().replace('for(let','trace();for(let'),target().replace('for(let','trace();for(let'),'unknown_call_between_array_operations'],
  ['component side effect',source().replace('for(let','this.notify();for(let'),target().replace('for(let','this.notify();for(let'),'unknown_component_read_or_effect'],
  ['reassigned buffer',source(),target().replace('for(let','pending=[];for(let'),'buffer_reassigned'],
  ['unknown comparator',source().replace('b.score-a.score','Math.random()-0.5'),target().replace('b.score-a.score','Math.random()-0.5'),'unknown_sort_comparator']
])test(`refuses ${label}`,()=>{
  const result=analyze(s,c)
  assert.equal(result.edits.length,0)
  assert.equal(result.proofs.length,0)
  assert.ok(result.reviews.some(x=>x.reason===reason),JSON.stringify(result.reviews))
})

test('frozen helpers close with one missing-prefix edit and no component-name rules',async()=>{
  const s=await fs.readFile(new URL('experiment_runs/real_system_experiment70_v6_20261130/inputs/048_MonitoringDashboard/MonitoringDashboard.vue',repository),'utf8')
  const c=await fs.readFile(new URL('experiment_runs/generation_repairs_v7_20261201/frontend_v21_remaining_three/MonitoringDashboard/candidate.san',repository),'utf8')
  const result=analyze(s,c)
  assert.deepEqual(result.proofs.map(x=>x.method),['initChartData','initRequestStats','initLogs'])
  assert.equal(result.edits.length,1)
  assert.equal(c.slice(result.edits[0].start,result.edits[0].end),'[]')
  assert.equal(result.edits[0].replacement,'[...this.data.get("systemLogs")]')
  const fixed=applyEdits(c,result.edits),after=analyze(s,fixed)
  assert.ok(after.proofs.every(x=>x.content_projection_complete&&!x.whole_method_equivalence_complete))
  assert.equal(after.edits.length,0)
  assert.equal(after.findings.filter(x=>x.code==='source_array_buffer_seed_not_landed').length,0)
  assert.equal(after.findings.filter(x=>x.code==='source_array_identity_observer_unproven').length,3)
  assert.equal(parse(fixed).descriptor.template.content,parse(c).descriptor.template.content)
})

test('source internal root aliases and closure captures remain diagnosed after a content repair',()=>{
  const s=source().replace('methods:{',"methods:{capture(){const retained=this.items;return ()=>retained.length},")
  const result=analyze(s,target())
  assert.equal(result.edits.length,1,'safe seed content repair remains independently reviewable')
  assert.equal(result.proofs[0].whole_method_equivalence_complete,false)
  const escape=result.source_internal_reference_inventory.items.find(x=>x.alias==='retained')
  assert.equal(escape.kind,'raw_root_value_escape')
  assert.equal(escape.captured_by_nested_function,true)
  assert.ok(result.findings.some(x=>x.code==='source_array_identity_observer_unproven'))
})

test('a raw array passed to a registered child is an internal identity boundary',()=>{
  const s=source().replace('<div/>','<held-list :items="items"/>').replace('methods:{',"components:{'held-list':Child},methods:{")
  const result=analyze(s,target())
  const escape=result.source_internal_reference_inventory.items.find(x=>x.kind==='registered_child_raw_prop')
  assert.deepEqual({tag:escape.tag,prop:escape.prop},{tag:'held-list',prop:'items'})
  assert.equal(result.proofs[0].identity_and_observer_complete,false)
})

test('computed raw-root returns propagate the child-prop identity boundary',()=>{
  const s=source().replace('<div/>','<held-list :items="visibleItems"/>').replace('methods:{',"components:{'held-list':Child},computed:{visibleItems(){return this.items}},methods:{")
  const result=analyze(s,target())
  const escape=result.source_internal_reference_inventory.items.find(x=>x.via_computed==='visibleItems')
  assert.equal(escape.kind,'registered_child_raw_prop')
  assert.equal(result.proofs[0].whole_method_equivalence_complete,false)
})

test('real helpers match state and native calls across two invocations with existing array contents',async()=>{
  const s=await fs.readFile(new URL('experiment_runs/real_system_experiment70_v6_20261130/inputs/048_MonitoringDashboard/MonitoringDashboard.vue',repository),'utf8')
  const c=await fs.readFile(new URL('experiment_runs/generation_repairs_v7_20261201/frontend_v21_remaining_three/MonitoringDashboard/candidate.san',repository),'utf8')
  const fixed=applyEdits(c,analyze(s,c).edits)
  const run=(code,sourceMode)=>{
    const nativeCalls=[],fixedMath=Object.create(Math)
    let randomIndex=0
    fixedMath.random=()=>{nativeCalls.push('random');return (++randomIndex*37%97)/97}
    class FixedDate {static now(){nativeCalls.push('now');return 1000000}}
    const module={exports:{}}
    vm.runInNewContext(parse(code).descriptor.script.content,{module,require,Math:fixedMath,Date:FixedDate,console})
    const methods=sourceMode?module.exports.methods:module.exports.prototype
    const state={cpuHistory:[{time:1,value:12}],memoryHistory:[{time:1,value:23}],requestStats:[{hour:'old',count:1}],systemLogs:[{id:'old',timestamp:2000000}]}
    const instance=sourceMode?state:{data:{get:k=>state[k],set:(k,v)=>{state[k]=v}}}
    for(let i=0;i<2;i++)for(const name of ['initChartData','initRequestStats','initLogs'])methods[name].call(instance)
    return JSON.parse(JSON.stringify({state,nativeCalls}))
  }
  const expected=run(s,true),actual=run(fixed,false)
  assert.deepEqual(actual,expected)
  assert.equal(actual.state.cpuHistory.length,121)
  assert.equal(actual.state.memoryHistory.length,121)
  assert.equal(actual.state.requestStats.length,12)
  assert.equal(actual.state.systemLogs.length,101)
  assert.ok(actual.state.systemLogs.some(x=>x.id==='old'))
})
