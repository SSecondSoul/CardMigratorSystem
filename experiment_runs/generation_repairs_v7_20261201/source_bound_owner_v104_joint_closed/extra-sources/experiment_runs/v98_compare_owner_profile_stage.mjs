// The original Source template is compiled by pinned Vue in an isolated browser.
// Only dependency observations are compared; there is no component pass claim.
import fs from 'node:fs'
import path from 'node:path'
import {createRequire} from 'node:module'
import {pathToFileURL,fileURLToPath} from 'node:url'
import {createIdentityDependencies} from './v94_identity_dependencies_stage.mjs'
import {createIdentityReadonlyCache} from './v95_identity_readonly_cache_stage.mjs'
import {evaluateIdentityProfile} from './v98_identity_profile_runtime_stage.mjs'
const input=JSON.parse(fs.readFileSync(0,'utf8')),engine=createRequire(path.join(input.project,'engine/package.json')),
  local=createRequire(path.join(input.project,'browser/package.json')),
  {compile}=await import(pathToFileURL(path.join(path.dirname(fileURLToPath(import.meta.url)),'v98_source_owner_profiles_stage.cjs')).href)
let browser
try{
  const compiled=compile(input.source,input.code),route=input.route??[],ownerPath='parent'+route.map(tag=>'.components.'+tag).join(''),
    owner=compiled.owners.find(item=>item.path===ownerPath)
  if(compiled.error||!owner?.eligible)throw Error(compiled.error??owner?.reason??'source_profile_owner_required')
  const parsed=engine('@vue/compiler-sfc').parse(input.source),script=parsed.descriptor.script.content,
    ast=engine('@babel/parser').parse(script,{sourceType:'unambiguous'}),exported=ast.program.body.find(node=>node.type==='ExportDefaultDeclaration'),
    sourceScript=exported?script.slice(0,exported.start)+'module.exports='+script.slice(exported.declaration.start):script
  browser=await local('puppeteer-core').launch({executablePath:input.executable,headless:true,
    args:['--disable-background-networking','--disable-extensions','--disable-sync']})
  const page=await browser.newPage();await page.setRequestInterception(true);page.on('request',request=>request.abort())
  await page.addScriptTag({content:fs.readFileSync(path.join(input.project,'frontend/node_modules/vue/dist/vue.global.js'),'utf8')})
  const result=await page.evaluate(({sourceScript,template,route,owner,state,makeDependencies,makeCache,evaluate})=>{
    const module={exports:{}};new Function('module','exports',sourceScript)(module,module.exports)
    let definition=module.exports
    for(const tag of route){const key=Object.keys(definition.components??{}).find(name=>name.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()===tag)
      if(!key)throw Error('source_profile_registered_route_missing');definition=definition.components[key]}
    if(route.length)template=definition.template
    const sourceRaw=structuredClone(state),raw=structuredClone(state),source=Vue.reactive(sourceRaw),publicThis={},refs={},sourceAliases=new WeakMap(),
      targetAliases=new WeakMap(),nativeTokens=[],sourceComputed=new Map(),computed={},methods={},sourceComputedRuns={},targetComputedRuns={}
    function aliases(value,path,map,seen=new Set()){
      if(!value||typeof value!=='object')return
      const paths=map.get(value)??[];paths.push(path);map.set(value,paths)
      if(seen.has(value))return
      const next=new Set(seen);next.add(value)
      for(const key of Object.keys(value))aliases(value[key],path.concat(Array.isArray(value)&&/^\d+$/.test(key)?Number(key):key),map,next)
    }
    aliases(sourceRaw,[],sourceAliases);aliases(raw,[],targetAliases)
    for(const name of Object.keys(state)){
      Object.defineProperty(publicThis,name,{get:()=>source[name]})
      refs[name]=Vue.toRef(source,name)
    }
    for(const [name,fn]of Object.entries(definition.methods??{})){
      if(Object.hasOwn(publicThis,name))throw Error('source_profile_method_state_collision')
      publicThis[name]=fn.bind(publicThis);refs[name]=publicThis[name]
    }
    for(const [name,plan]of Object.entries(owner.computed)){
      sourceComputedRuns[name]=0;targetComputedRuns[name]=0
      const value=Vue.computed(()=>{sourceComputedRuns[name]++;return definition.computed[name].call(publicThis)})
      sourceComputed.set(value,name);refs[name]=value
      Object.defineProperty(publicThis,name,{get:()=>value.value})
      const run=new Function('return ('+plan.callback+')')()
      computed[name]=context=>{targetComputedRuns[name]++;return run(context)}
    }
    for(const [name,plan]of Object.entries(owner.methods))methods[name]=new Function('return ('+plan.callback+')')()
    const dependencies=new Function('return ('+makeDependencies+')')()()
    dependencies.markOwned(raw)
    const cache=new Function('return ('+makeCache+')')()(name=>({target:raw,key:name,value:raw[name]}),computed,dependencies),
      frame=dependencies.begin(name=>cache.has(name)?cache.binding(name):{target:raw,key:name,value:raw[name]}),
      readToken=(target,key,kind)=>({target,key,kind})
    const track=event=>{
      if(sourceComputed.has(event.target)){nativeTokens.push({path:['@computed',sourceComputed.get(event.target)],kind:'value'});return}
      const paths=sourceAliases.get(event.target)
      if(!paths)throw Error('source_render_tracker_unknown_target')
      if(typeof event.key==='symbol'){
        if(Array.isArray(event.target)&&String(event.key).includes('Array iterate')){
          for(const path of paths)nativeTokens.push({path,kind:'iterate'});return
        }
        throw Error('source_render_tracker_unhandled_symbol')
      }
      if(event.type!=='get')throw Error('source_render_tracker_unhandled_kind:'+event.type)
      for(const path of paths)nativeTokens.push(Array.isArray(event.target)&&event.key==='length'?{path,kind:'length'}:
        {path:path.concat(Array.isArray(event.target)&&/^\d+$/.test(String(event.key))?Number(event.key):event.key),kind:'value'})
    }
    const stubs=Object.fromEntries(Object.keys(definition.components??{}).map(name=>[name,{render(){return null}}]))
    const app=Vue.createApp({setup:()=>refs,components:stubs,template,renderTracked:track})
    app.mount(document.createElement('div'))
    const execute=new Function('return ('+evaluate+')')()
    execute(frame.context,owner.plan,methods)
    const targetTokens=[]
    for(const dep of frame.dependencies){
      let computedName
      for(const name of Object.keys(owner.computed)){const binding=cache.binding(name)
        if(dep.target===binding.target&&dep.key===binding.key){computedName=name;break}}
      if(computedName){targetTokens.push({path:['@computed',computedName],kind:'value'});continue}
      const paths=targetAliases.get(dep.target)
      if(!paths)throw Error('target_profile_tracker_unknown_target')
      for(const path of paths)targetTokens.push({path:dep.kind==='value'?path.concat(Array.isArray(dep.target)&&/^\d+$/.test(dep.key)?Number(dep.key):dep.key):path,kind:dep.kind})
    }
    const canonical=rows=>[...new Set(rows.map(row=>JSON.stringify(row)))].sort(),first=canonical(nativeTokens),second=canonical(targetTokens)
    app.unmount()
    return {tokens_equal:JSON.stringify(first)===JSON.stringify(second),source_tokens:first.map(JSON.parse),target_tokens:second.map(JSON.parse),
      source_computed_runs:sourceComputedRuns,target_computed_runs:targetComputedRuns,
      computed_runs_equal:JSON.stringify(sourceComputedRuns)===JSON.stringify(targetComputedRuns),
      production_admission:false,source_component_hooks_executed:false,target_renderer_composition_proven:false}
  },{sourceScript,template:parsed.descriptor.template.content,route,owner,state:input.state,
    makeDependencies:createIdentityDependencies.toString(),makeCache:createIdentityReadonlyCache.toString(),evaluate:evaluateIdentityProfile.toString()})
  process.stdout.write(JSON.stringify(result))
}catch(error){process.stdout.write(JSON.stringify({error:error.message,production_admission:false}));process.exitCode=2}
finally{if(browser)await browser.close()}
