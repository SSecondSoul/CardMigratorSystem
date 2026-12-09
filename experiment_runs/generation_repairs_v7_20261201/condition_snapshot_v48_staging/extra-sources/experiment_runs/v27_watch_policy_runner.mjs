// Execute the production BrowserEvaluator subprocess path unchanged.
// The only fault injection is fixture-local Storage.setItem throwing once.
import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {createRequire} from 'node:module'
import {spawn} from 'node:child_process'
import {createHash} from 'node:crypto'
import {createDeferredCommitQueue} from './v27_watch_policy_scheduler_stage.mjs'

export const repository=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
export const project=path.join(repository,'migration_system')
export const engine=path.join(project,'engine')
const require=createRequire(path.join(engine,'package.json'))
const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),generate=require('@babel/generator').default
const {sourceParent}=require('./migration_pipeline/utils/source_render_call_semantics.cjs')
const watcher=require('./migration_pipeline/utils/source_parent_watch_semantics.cjs')
const injection=`(()=>{window.__v27Channels=[];
const record=(kind,error)=>{window.__v27Channels.push({kind,name:error?.name??'Error',message:error?.message??String(error)});const node=document.getElementById('fault-events');if(node)node.textContent=JSON.stringify(window.__v27Channels)};
window.addEventListener('unhandledrejection',event=>record('unhandledrejection',event.reason));
window.addEventListener('error',event=>record('error',event.error));
const original=Storage.prototype.setItem;let remaining=1;
Storage.prototype.setItem=function(key,value){if(remaining>0){remaining--;throw new DOMException('V27StorageFailure','QuotaExceededError')}return original.call(this,key,value)};})();`
const templateVue=`<div><button id="go" @click="trigger">go</button><p id="state">{{a.n}}|{{b.n}}|{{first}}|{{second}}|{{trace}}</p><pre id="fault-events"></pre></div>`
const templateSan=templateVue.replace('@click="trigger"','on-click="trigger"')
export const source=`<template>${templateVue}</template><script>${injection}
module.exports={name:'V27WatcherCase',data(){return {a:{n:0},b:{n:0},first:0,second:0,trace:''}},
watch:{a:{deep:true,handler(){this.onA()}},b:{deep:true,handler(){this.onB()}}},
mounted(){},beforeDestroy(){},methods:{
trigger(){this.a={n:this.a.n+1};this.b={n:this.b.n+1};this.trace=this.trace+'click;'},
onA(){this.trace=this.trace+'A-before;';localStorage.setItem('v27',JSON.stringify(this.a));this.trace=this.trace+'A-after;';this.first=this.first+1},
onB(){this.trace=this.trace+'B;';this.second=this.second+1}}};</script>`

export function candidate(mode='production-promise') {
  const ast=parser.parse(parse(source).descriptor.script.content,{sourceType:'unambiguous'}),spec=watcher.inspection.sourceSpec(sourceParent(ast))
  let inited=generate(watcher.inspection.callbacks(spec),{comments:false}).code
  if(mode==='public-san-nextTick')inited=inited.replace('Promise.resolve().then(flush)','san.nextTick(flush)')
  if(mode==='raw-sync')inited="inited(){this.watch('a',()=>this.onA());this.watch('b',()=>this.onB())}"
  if(mode==='public-silent-commit')inited="inited(){this.__v27Queue=__createV27Queue(this,['a','b','first','second','trace'],[{field:'a',run:()=>{this.onA()}},{field:'b',run:()=>{this.onB()}}])}"
  if(!['production-promise','public-san-nextTick','raw-sync','public-silent-commit'].includes(mode))throw Error('unknown_mode')
  let code=`<template>${templateSan}</template><script>${injection}
${mode==='public-silent-commit'?'const __createV27Queue=('+createDeferredCommitQueue.toString()+');':''}
const san=require('san');const DataTypes=san.DataTypes;module.exports=san.defineComponent({
name:'V27WatcherCase',dataTypes:{},initData(){return {a:{n:0},b:{n:0},first:0,second:0,trace:''}},
${inited},attached(){},disposed(){if(this.__sourceParentWatchDispose_v1)this.__sourceParentWatchDispose_v1()},
trigger(){this.data.set('a',{n:this.data.get('a').n+1});this.data.set('b',{n:this.data.get('b').n+1});this.data.set('trace',this.data.get('trace')+'click;')},
onA(){this.data.set('trace',this.data.get('trace')+'A-before;');localStorage.setItem('v27',JSON.stringify(this.data.get('a')));this.data.set('trace',this.data.get('trace')+'A-after;');this.data.set('first',this.data.get('first')+1)},
onB(){this.data.set('trace',this.data.get('trace')+'B;');this.data.set('second',this.data.get('second')+1)}});</script>`
  if(mode==='public-silent-commit')code=code.replaceAll('this.data.set(','this.__v27Queue.write(')
    .replace('disposed(){if(this.__sourceParentWatchDispose_v1)this.__sourceParentWatchDispose_v1()}',
      'disposed(){this.__v27Queue.dispose()}')
  return code
}

const summarize=side=>({
  snapshots:side.snapshots?.map(s=>({name:s.name,text:s.styles?.find(x=>x.tag==='p')?.text??null,
    error_channels:s.styles?.find(x=>x.tag==='pre')?.text??null})),
  errors:side.errors,warnings:side.warnings,blocked_requests:side.blocked_requests,evidence_overflow:side.evidence_overflow
})
export async function evaluateCase(mode='production-promise') {
  const executable=process.env.CARDMIG_BROWSER_EXECUTABLE||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
  if(!fs.existsSync(executable))throw Error('production_browser_not_found')
  const code=candidate(mode),request={repository:engine,project,source,code,props:{},
    actions:[{type:'click',selector:'#go',name:'first-failing-turn'},{type:'click',selector:'#go',name:'second-recovery-turn'}],
    browser:{enabled:true,width:1280,height:900,settle_ms:500},executable,action:'evaluate'}
  const raw=await new Promise((resolve,reject)=>{
    const child=spawn(process.execPath,[path.join(project,'browser/evaluate.mjs')],{cwd:project,windowsHide:true,stdio:['pipe','pipe','pipe']})
    let stdout='',stderr=''
    const timer=setTimeout(()=>{child.kill();reject(Error('production_evaluator_timeout'))},60000)
    child.stdout.on('data',chunk=>{stdout+=String(chunk);if(stdout.length>64*1024*1024){child.kill();reject(Error('production_evidence_too_large'))}})
    child.stderr.on('data',chunk=>{stderr+=String(chunk)})
    child.once('error',error=>{clearTimeout(timer);reject(error)})
    child.once('close',exitCode=>{clearTimeout(timer);try{resolve(JSON.parse(stdout))}catch{reject(Error('invalid_evaluator_output:'+exitCode+':'+stderr.slice(0,1500)+':'+stdout.slice(0,1500)))}})
    child.stdin.end(JSON.stringify(request))
  })
  return {mode,status:raw.status,browser_version:raw.browser_version,puppeteer_version:raw.puppeteer_version,
    source_sha256:sha(source),target_sha256:sha(code),vue:summarize(raw.vue??{}),san:summarize(raw.san??{}),
    syntax:raw.syntax,error:raw.error,diagnostic:raw.diagnostic,production_policy_codes:watcher.run({vue:source,code,repair:false}).findings.map(x=>x.code)}
}

export const sha=text=>createHash('sha256').update(text).digest('hex')

if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)) {
  const results=[]
  for(const mode of ['production-promise','public-san-nextTick','raw-sync','public-silent-commit'])results.push(await evaluateCase(mode))
  console.log(JSON.stringify({evaluator_sha256:sha(fs.readFileSync(path.join(project,'browser/evaluate.mjs'),'utf8')),
    vue_runtime_sha256:sha(fs.readFileSync(path.join(project,'frontend/node_modules/vue/dist/vue.global.js'),'utf8')),
    san_runtime_sha256:sha(fs.readFileSync(require.resolve('san/dist/san.dev.js'),'utf8')),
    vue_runtime_version:require(path.join(project,'frontend/node_modules/vue/package.json')).version,
    san_runtime_version:require('san/package.json').version,results},null,2))
}
