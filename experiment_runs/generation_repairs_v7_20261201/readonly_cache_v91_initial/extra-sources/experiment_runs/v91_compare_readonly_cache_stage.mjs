import fs from 'node:fs'
import path from 'node:path'
import {createRequire} from 'node:module'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {traceReadonly} from './v89_readonly_dependency_runtime_stage.mjs'
import {createReadonlyCache} from './v91_readonly_cache_stage.mjs'
const input=JSON.parse(fs.readFileSync(0,'utf8')),engine=createRequire(path.join(input.project,'engine/package.json')),
  local=createRequire(path.join(input.project,'browser/package.json')),
  {plan}=await import(pathToFileURL(path.join(path.dirname(fileURLToPath(import.meta.url)),'v89_readonly_dependency_trace_stage.cjs')).href)
let browser
try{
  const compiled=plan(input.source,input.code,input.name)
  if(!compiled.eligible)throw Error(compiled.reason)
  const script=engine('@vue/compiler-sfc').parse(input.source).descriptor.script.content,
    ast=engine('@babel/parser').parse(script,{sourceType:'unambiguous'}),exported=ast.program.body.find(n=>n.type==='ExportDefaultDeclaration'),
    sourceScript=exported?script.slice(0,exported.start)+'module.exports='+script.slice(exported.declaration.start):script
  browser=await local('puppeteer-core').launch({executablePath:input.executable,headless:true,args:['--disable-background-networking','--disable-extensions','--disable-sync']})
  const page=await browser.newPage();await page.setRequestInterception(true);page.on('request',r=>r.abort())
  await page.addScriptTag({content:fs.readFileSync(path.join(input.project,'frontend/node_modules/vue/dist/vue.global.js'),'utf8')})
  const result=await page.evaluate(({sourceScript,callback,state,name,traceCode,cacheCode,actions})=>{
    const module={exports:{}};new Function('module','exports',sourceScript)(module,module.exports)
    const source=Vue.reactive(state),raw=JSON.parse(JSON.stringify(state)),definition=module.exports
    for(const [key,fn] of Object.entries(definition.methods??{})){
      if(Object.prototype.hasOwnProperty.call(state,key))throw Error('source_state_method_collision')
      Object.defineProperty(state,key,{value:fn.bind(source),configurable:true})
    }
    let sourceRuns=0,targetRuns=0
    const computed=Vue.computed(()=>{sourceRuns++;return definition.computed[name].call(source)}),
      run=new Function('return ('+callback+')')(),
      cache=new Function('return ('+cacheCode+')')()(()=>raw,{value:context=>{targetRuns++;return run(context)}},new Function('return ('+traceCode+')')())
    const at=(object,path)=>path.reduce((v,key)=>v[key],object),expr=path=>({paths:path.map(value=>({value}))}),
      clone=value=>value===undefined?undefined:JSON.parse(JSON.stringify(value)),rows=[]
    let previousSource,previousTarget,hasPrevious=false
    const serial=value=>value===undefined?{undefined:true}:JSON.parse(JSON.stringify(value))
    for(const action of actions){
      if(action.type==='read'){
        let first,second,aError=null,bError=null
        try{first=computed.value}catch(error){aError={name:error.name,message:error.message}}
        try{second=cache.get('value')}catch(error){bError={name:error.name,message:error.message}}
        const observed={name:action.name,source_runs:sourceRuns,target_runs:targetRuns,
          source_error:aError,target_error:bError,source_value:aError?null:serial(first),target_value:bError?null:serial(second),
          source_same_identity:!aError&&hasPrevious?Object.is(first,previousSource):null,
          target_same_identity:!bError&&hasPrevious?Object.is(second,previousTarget):null,
          cache:cache.inspect('value')}
        if(!aError&&!bError){previousSource=first;previousTarget=second;hasPrevious=true}
        observed.equal=JSON.stringify(aError)===JSON.stringify(bError)
          &&JSON.stringify(observed.source_value)===JSON.stringify(observed.target_value)
          &&sourceRuns===targetRuns&&observed.source_same_identity===observed.target_same_identity
        rows.push(observed)
      }else if(action.type==='set'){
        const parent=action.path.slice(0,-1),key=action.path.at(-1),oldValue=at(raw,action.path),
          a=action.ref?at(source,action.ref):clone(action.value),b=action.ref?at(raw,action.ref):clone(action.value)
        at(source,parent)[key]=a;at(raw,parent)[key]=b
        cache.notify({type:1,expr:expr(action.path),oldValue,value:b})
      }else if(['push','splice','splice-same'].includes(action.type)){
        const a=at(source,action.path),b=at(raw,action.path),beforeLength=b.length
        let index,deleted,insertions
        if(action.type==='push'){
          index=b.length;insertions=clone(action.values);a.push(...clone(action.values));b.push(...insertions);deleted=[]
        }else{
          const number=Number(action.index),integer=Number.isNaN(number)?0:Math.trunc(number)
          index=integer<0?Math.max(beforeLength+integer,0):Math.min(integer,beforeLength)
          const same=action.type==='splice-same'
          const first=same?a.slice(index,index+action.count):clone(action.values??[])
          insertions=same?b.slice(index,index+action.count):clone(action.values??[])
          a.splice(action.index,action.count,...first);deleted=b.splice(action.index,action.count,...insertions)
        }
        cache.notify({type:2,expr:expr(action.path),index,deleteCount:deleted.length,value:deleted,insertions})
      }else throw Error('unsupported_cache_oracle_action')
    }
    return {rows,all_equal:rows.every(row=>row.equal),production_admission:false,
      source_scheduler_or_view_equivalence_proven:false}
  },{sourceScript,callback:compiled.callback,state:input.state,name:input.name,traceCode:traceReadonly.toString(),cacheCode:createReadonlyCache.toString(),actions:input.actions})
  process.stdout.write(JSON.stringify(result))
}catch(error){process.stdout.write(JSON.stringify({error:error.message,production_admission:false}));process.exitCode=2}
finally{if(browser)await browser.close()}
