import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import vm from 'node:vm'
import {analyzeExistingStartupAlias} from '../browser/source-startup-alias.mjs'
import {createRequire} from 'node:module'
const require=createRequire(new URL('../engine/package.json',import.meta.url))
const repository=new URL('../../',import.meta.url)
function applyEdits(code,edits){
  const ordered=[...edits].sort((a,b)=>b.start-a.start||b.end-a.end)
  for(let i=1;i<ordered.length;i++)if(ordered[i].end>ordered[i-1].start)throw Error('overlapping_edits')
  for(const e of ordered)code=code.slice(0,e.start)+e.replacement+code.slice(e.end)
  return code
}
import {sourceReservedStartupEdits} from '../browser/option-shapes.mjs'

const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser')
const {one,sourceParent,same}=require('./migration_pipeline/utils/source_render_call_semantics.cjs')
const {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
const source=`<template><div>{{date}}{{clock}}</div></template><script>
module.exports={data(){return {date:'',clock:'',rows:[],config:{enabled:true},ready:false}},
mounted(){this.initData();this.start();if(this.config.enabled){this.refresh()}this.notify('ready')},
methods:{initData(){this.updateTime();this.fillRows();this.loadConfig()},
updateTime(){const snap=new Date();this.date=snap.toLocaleDateString('zh-CN');this.clock=snap.toLocaleTimeString('zh-CN')},
fillRows(){this.rows=[1]},loadConfig(){this.ready=true},start(){},refresh(){},notify(message){}}};
</script>`
const target=`<template><div>{{date}}{{clock}}</div></template><script>
const san=require('san');module.exports=san.defineComponent({
initData(){return {date:'',clock:'',rows:[],config:{enabled:!0},ready:!1}},
attached(){this.data.set('date',(new Date()).toLocaleDateString('zh-CN'));this.data.set('clock',(new Date()).toLocaleTimeString('zh-CN'));this.start();if(this.data.get('config').enabled){this.refresh()}this.notify('ready')},
bootCopied(){this.updateTime();this.fillRows();this.loadConfig()},
updateTime(){const snap=new Date();this.data.set('date',snap.toLocaleDateString('zh-CN'));this.data.set('clock',snap.toLocaleTimeString('zh-CN'))},
fillRows(){this.data.set('rows',[1])},loadConfig(){this.data.set('ready',true)},start(){},refresh(){},notify(message){}});
</script>`
const analyze=(s=source,c=target)=>analyzeExistingStartupAlias(s,c,require)
const repair=(s=source,c=target)=>applyEdits(c,analyze(s,c).edits)
const parseObject=(s,target=false)=>(target?parentOf:sourceParent)(parser.parse(parse(s).descriptor.script.content,{sourceType:'unambiguous'}))

test('reuses an arbitrary existing alias and edits only its corrupt inline prefix',()=>{
  const proof=analyze()
  assert.deepEqual(proof.refusals,[])
  assert.equal(proof.edits.length,1)
  assert.equal(proof.edits[0].replacement,'this.bootCopied();')
  assert.ok(proof.helper_projections.every(p=>p.exact_direct_state_projection))
  assert.equal(sourceReservedStartupEdits(source,target,require).length,0,'old factory/alias/hook gates refuse this input')
  const patched=repair()
  assert.equal(analyze(source,patched).edits.length,0)
  assert.equal(analyze(source,patched).proofs[0].kind,'already_source_closed')
  const a=parseObject(target,true),b=parseObject(patched,true)
  const other=o=>({...o,properties:o.properties.filter(p=>key(p)!=='attached')})
  assert.ok(same(other(a),other(b)),'factory, alias and helper methods are physically untouched')
  assert.equal(parse(patched).descriptor.template.content,parse(target).descriptor.template.content)
})

test('a stepping Date exposes bad inline splitting and repaired single-snapshot startup',()=>{
  function execute(code,sourceMode=false) {
    const calls=[],state={date:'',clock:'',rows:[],config:{enabled:true},ready:false}
    let captures=0
    class TickDate {
      constructor(){this.tick=++captures}
      toLocaleDateString(){return 'date@'+this.tick}
      toLocaleTimeString(){return 'clock@'+this.tick}
    }
    const module={exports:{}}
    vm.runInNewContext(parse(code).descriptor.script.content,{module,Date:TickDate,require:()=>({defineComponent:o=>o})})
    const root=module.exports,methods=sourceMode?root.methods:root
    const instance=sourceMode?state:{data:{get:k=>state[k],set:(k,v)=>{state[k]=v}}}
    for(const name of ['initData','bootCopied','updateTime','fillRows','loadConfig'])if(methods[name])instance[name]=methods[name]
    for(const name of ['start','refresh','notify'])instance[name]=(...args)=>calls.push([name,...args])
    ;(sourceMode?root.mounted:root.attached).call(instance)
    return JSON.parse(JSON.stringify({captures,state,calls}))
  }
  const bad=execute(target),fixed=execute(repair()),expected=execute(source,true)
  assert.equal(bad.captures,2)
  assert.equal(bad.state.date,'date@1')
  assert.equal(bad.state.clock,'clock@2')
  assert.equal(fixed.captures,1)
  assert.equal(fixed.state.date,'date@1')
  assert.equal(fixed.state.clock,'clock@1')
  assert.deepEqual(fixed,expected)
})

for(const [label,mutate,expected] of [
  ['missing alias',c=>c.replace('bootCopied(){this.updateTime();this.fillRows();this.loadConfig()},',''),'existing_alias_not_unique_exact_source_wrapper'],
  ['reordered wrapper',c=>c.replace('bootCopied(){this.updateTime();this.fillRows();this.loadConfig()}','bootCopied(){this.fillRows();this.updateTime();this.loadConfig()}'),'existing_alias_not_unique_exact_source_wrapper'],
  ['duplicate alias',c=>c.replace('bootCopied(){','another(){this.updateTime();this.fillRows();this.loadConfig()},bootCopied(){'),'existing_alias_not_unique_exact_source_wrapper'],
  ['changed date helper',c=>c.replace("snap.toLocaleTimeString('zh-CN')","snap.toLocaleTimeString('en-US')"),'existing_date_helper_not_source_projection'],
  ['changed inline locale',c=>c.replace("(new Date()).toLocaleTimeString('zh-CN')","(new Date()).toLocaleTimeString('en-US')"),'target_prefix_not_exact_duplicated_date_capture'],
  ['extra prefix effect',c=>c.replace('attached(){',"attached(){this.notify('extra');"),'target_prefix_not_exact_duplicated_date_capture'],
  ['different remainder',c=>c.replace("this.notify('ready')","this.notify('changed')"),'mounted_remainder_not_closed'],
  ['nonliteral factory',c=>c.replace('ready:!1','ready:compute()'),'unknown_factory_or_hook'],
  ['alias namespace collision',c=>c.replace('ready:!1','ready:!1,bootCopied:false'),'existing_alias_not_unique_exact_source_wrapper'],
  ['Date shadow',c=>c.replace("const san=require('san');","const Date=Fake;const san=require('san');"),'uncertain_receiver_or_reserved_reference'],
  ['prototype mutation',c=>c.replace("const san=require('san');","Date.prototype.toLocaleDateString=()=>0;const san=require('san');"),'uncertain_receiver_or_reserved_reference']
])test(`refuses ${label}`,()=>{
  const result=analyze(source,mutate(target))
  assert.equal(result.edits.length,0)
  assert.ok(result.refusals.includes(expected),JSON.stringify(result.refusals))
})

test('source must actually begin mounted with its business wrapper',()=>{
  const result=analyze(source.replace('mounted(){this.initData();this.start();','mounted(){this.start();this.initData();'),target)
  assert.deepEqual(result.refusals,['source_wrapper_not_first_mounted_statement'])
})

test('capture variable names do not collide with generated San data member names',()=>{
  assert.equal(analyze(source.replaceAll('snap','data'),target.replaceAll('snap','data')).edits.length,1)
})

test('frozen real candidate: one prefix edit closes mounted and preserves all existing options',async()=>{
  const s=await fs.readFile(new URL('experiment_runs/real_system_experiment70_v6_20261130/inputs/048_MonitoringDashboard/MonitoringDashboard.vue',repository),'utf8')
  const c=await fs.readFile(new URL('experiment_runs/generation_repairs_v7_20261201/frontend_v21_remaining_three/MonitoringDashboard/candidate.san',repository),'utf8')
  const result=analyze(s,c)
  assert.deepEqual(result.refusals,[])
  assert.equal(result.edits.length,1)
  assert.equal(result.edits[0].replacement,'this.initDataImpl();')
  assert.deepEqual(result.proofs[0].calls,['updateDateTime','initChartData','initRequestStats','initAlerts','initLogs','initServices','loadSettings'])
  assert.deepEqual(result.helper_projections.filter(p=>p.exact_direct_state_projection).map(p=>p.name),['updateDateTime','initAlerts','initServices','loadSettings'])
  const patched=applyEdits(c,result.edits),before=parseObject(c,true),after=parseObject(patched,true)
  const other=o=>({...o,properties:o.properties.filter(p=>key(p)!=='attached')})
  assert.ok(same(other(before),other(after)))
  assert.ok(same({type:'BlockStatement',body:one(before,'attached').body.body.slice(2)},
    {type:'BlockStatement',body:one(after,'attached').body.body.slice(1)}))
  assert.equal(analyze(s,patched).edits.length,0)
  assert.equal(parse(patched).descriptor.template.content,parse(c).descriptor.template.content)
})

test('real initLogs proves why startup closure must not imply whole-helper equivalence',async()=>{
  const s=await fs.readFile(new URL('experiment_runs/real_system_experiment70_v6_20261130/inputs/048_MonitoringDashboard/MonitoringDashboard.vue',repository),'utf8')
  const c=await fs.readFile(new URL('experiment_runs/generation_repairs_v7_20261201/frontend_v21_remaining_three/MonitoringDashboard/candidate.san',repository),'utf8')
  const run=(code,sourceMode)=>{
    const fixedMath=Object.create(Math);fixedMath.random=()=>0.5
    class FixedDate {static now(){return 1000000}}
    const module={exports:{}}
    vm.runInNewContext(parse(code).descriptor.script.content,{module,require,Math:fixedMath,Date:FixedDate,console})
    const state={systemLogs:[{id:'existing',timestamp:2000000}]}
    if(sourceMode)module.exports.methods.initLogs.call(state)
    else module.exports.prototype.initLogs.call({data:{get:k=>state[k],set:(k,v)=>{state[k]=v}}})
    return state.systemLogs
  }
  const sourceLogs=run(s,true),targetLogs=run(c,false)
  assert.equal(sourceLogs.length,51)
  assert.equal(targetLogs.length,50)
  assert.equal(sourceLogs.some(x=>x.id==='existing'),true)
  assert.equal(targetLogs.some(x=>x.id==='existing'),false)
})


