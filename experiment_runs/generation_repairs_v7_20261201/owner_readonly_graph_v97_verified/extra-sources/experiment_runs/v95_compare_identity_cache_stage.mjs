import fs from 'node:fs'
import path from 'node:path'
import {createRequire} from 'node:module'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {createIdentityDependencies} from './v94_identity_dependencies_stage.mjs'
import {createIdentityReadonlyCache} from './v95_identity_readonly_cache_stage.mjs'
const input=JSON.parse(fs.readFileSync(0,'utf8')),engine=createRequire(path.join(input.project,'engine/package.json')),
  local=createRequire(path.join(input.project,'browser/package.json')),
  {plan}=await import(pathToFileURL(path.join(path.dirname(fileURLToPath(import.meta.url)),input.owner_observer?
    'v97_owner_readonly_plan_stage.cjs':'v95_readonly_graph_plan_stage.cjs')).href)
let browser
try{
  const callbacks={}
  for(const name of input.names){const compiled=plan(input.source,input.code,name,input.route??[])
    if(!compiled.eligible)throw Error(name+':'+compiled.reason);callbacks[name]=compiled.callback}
  const script=engine('@vue/compiler-sfc').parse(input.source).descriptor.script.content,
    ast=engine('@babel/parser').parse(script,{sourceType:'unambiguous'}),exported=ast.program.body.find(n=>n.type==='ExportDefaultDeclaration'),
    sourceScript=exported?script.slice(0,exported.start)+'module.exports='+script.slice(exported.declaration.start):script
  browser=await local('puppeteer-core').launch({executablePath:input.executable,headless:true,args:['--disable-background-networking','--disable-extensions','--disable-sync']})
  const page=await browser.newPage();await page.setRequestInterception(true);page.on('request',r=>r.abort())
  await page.addScriptTag({content:fs.readFileSync(path.join(input.project,'frontend/node_modules/vue/dist/vue.global.js'),'utf8')})
  const result=await page.evaluate(({sourceScript,callbacks,state,actions,makeDependencies,makeCache,route})=>{
    const module={exports:{}};new Function('module','exports',sourceScript)(module,module.exports)
    const raw=structuredClone(state),
      dependencies=new Function('return ('+makeDependencies+')')()(),runs={source:{},target:{}},computed={},definitions={}
    let definition=module.exports
    for(const tag of route){const key=Object.keys(definition.components??{}).find(name=>name.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()===tag)
      if(!key)throw Error('source_readonly_owner_route_missing');definition=definition.components[key]}
    const nativeComputed={}
    for(const key of Object.keys(definition.methods??{}))if(Object.hasOwn(state,key))throw Error('source_state_method_collision')
    for(const [name,callback]of Object.entries(callbacks)){
      runs.source[name]=0;runs.target[name]=0
      nativeComputed[name]=function(){runs.source[name]++;return definition.computed[name].call(this)}
      const run=new Function('return ('+callback+')')()
      definitions[name]=context=>{runs.target[name]++;return run(context)}
    }
    // Native Options instance owns computed unwrapping. Defining computed
    // accessors on a generic reactive object would wrongly proxy fresh arrays.
    // Hooks/render are intentionally excluded: this is a getter oracle only.
    const sourceApp=Vue.createApp({data:()=>structuredClone(state),computed:nativeComputed,
      methods:definition.methods??{},render(){return null}}),source=sourceApp.mount(document.createElement('div'))
    for(const name of Object.keys(callbacks))computed[name]={get value(){return source[name]}}
    dependencies.markOwned(raw)
    const cache=new Function('return ('+makeCache+')')()(key=>({target:raw,key,value:raw[key]}),definitions,dependencies),
      rows=[],aliases=new Map(),previous={},at=(root,path)=>path.reduce((value,key)=>value[key],root),
      serial=value=>value===undefined?{undefined:true}:JSON.parse(JSON.stringify(value))
    for(const action of actions){
      if(action.type==='read'){
        let first,second,aError=null,bError=null
        try{first=computed[action.getter].value}catch(error){aError={name:error.name,message:error.message}}
        try{second=cache.get(action.getter)}catch(error){bError={name:error.name,message:error.message}}
        const old=previous[action.getter],row={name:action.name,getter:action.getter,source_runs:{...runs.source},target_runs:{...runs.target},
          source_error:aError,target_error:bError,source_value:aError?null:serial(first),target_value:bError?null:serial(second),
          source_same:old&&!aError?Object.is(old.source,first):null,target_same:old&&!bError?Object.is(old.target,second):null}
        if(!aError&&!bError)previous[action.getter]={source:first,target:second}
        row.equal=JSON.stringify(row.source_runs)===JSON.stringify(row.target_runs)&&JSON.stringify(aError)===JSON.stringify(bError)
          &&JSON.stringify(row.source_value)===JSON.stringify(row.target_value)&&row.source_same===row.target_same
        rows.push(row);continue
      }
      if(action.type==='capture'){aliases.set(action.name,{source:at(source,action.path),target:at(raw,action.path)});continue}
      const base=action.alias?aliases.get(action.alias):{source,target:raw},
        a=at(base.source,action.path??[]),b=at(base.target,action.path??[])
      if(action.type==='set'){
        const key=action.key,oldValue=b[key],hadKey=Object.hasOwn(b,key),oldLength=Array.isArray(b)?b.length:undefined,
          alias=action.alias_value?aliases.get(action.alias_value):null,
          value=alias?alias.target:structuredClone(action.value)
        a[key]=alias?alias.source:structuredClone(action.value);b[key]=value
        cache.notify({type:'set',target:b,key,hadKey,oldValue,value,oldLength})
      }else if(action.type==='splice'||action.type==='splice-same'){
        const length=b.length,integer=Math.trunc(action.index),index=integer<0?Math.max(length+integer,0):Math.min(length,integer),
          first=action.type==='splice-same'?a.slice(index,index+action.count):structuredClone(action.values??[]),
          insertions=action.type==='splice-same'?b.slice(index,index+action.count):structuredClone(action.values??[])
        a.splice(action.index,action.count,...first)
        const deleted=b.splice(action.index,action.count,...insertions)
        cache.notify({type:'splice',target:b,index,deleted,insertions})
      }else throw Error('identity_cache_action_unproven')
    }
    sourceApp.unmount()
    return {rows,all_equal:rows.every(row=>row.equal),native_options_getter_oracle:true,
      production_admission:false,source_scheduler_or_view_equivalence_proven:false}
  },{sourceScript,callbacks,state:input.state,actions:input.actions,route:input.route??[],makeDependencies:createIdentityDependencies.toString(),makeCache:createIdentityReadonlyCache.toString()})
  process.stdout.write(JSON.stringify(result))
}catch(error){process.stdout.write(JSON.stringify({error:error.message,production_admission:false}));process.exitCode=2}
finally{if(browser)await browser.close()}
