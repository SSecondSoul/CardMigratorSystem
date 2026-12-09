// Native Vue effects are the oracle. Target observation uses raw records, never
// a Vue runtime/proxy. Fixture callbacks execute only in the isolated browser.
import fs from 'node:fs'
import path from 'node:path'
import {createRequire} from 'node:module'
import {createIdentityDependencies} from './v94_identity_dependencies_stage.mjs'
const input=JSON.parse(fs.readFileSync(0,'utf8'))
const require=createRequire(path.join(input.project,'browser/package.json'))
let browser
try{
  browser=await require('puppeteer-core').launch({executablePath:input.executable,headless:true,
    args:['--disable-background-networking','--disable-extensions','--disable-sync']})
  const page=await browser.newPage()
  await page.setRequestInterception(true);page.on('request',request=>request.abort())
  await page.addScriptTag({content:fs.readFileSync(path.join(input.project,'frontend/node_modules/vue/dist/vue.global.js'),'utf8')})
  const result=await page.evaluate(({spec,make})=>{
    const makeDependencies=new Function('return ('+make+')')(),dependencies=makeDependencies(),
      sourceRaw=structuredClone(spec.state),target=structuredClone(spec.state),rows=[],sourceTokens=[],
      sourceRead=new Function('state','context',spec.source_read),targetRead=new Function('state','context',spec.target_read)
    let source
    dependencies.markContainer(target)
    if(spec.shallow){
      for(const key of spec.reactive_fields??[]){sourceRaw[key]=Vue.reactive(sourceRaw[key]);dependencies.markOwned(target[key])}
      source=Vue.shallowReactive(sourceRaw)
    }else{source=Vue.reactive(sourceRaw);dependencies.markOwned(target)}
    const resolve=name=>({target,key:name,value:target[name]}),aliases=new Map(),owner={},sourceNotices=[],targetNotices=[]
    let lastSource,lastTarget,runner
    const sourceEval=()=>{sourceTokens.length=0;lastSource=sourceRead(source,{traverse:Vue.traverse})}
    // Use native watch traversal through an explicit readonly walk, because the
    // global build does not expose internal traverse as a stable public API.
    const traverse=value=>{if(value&&typeof value==='object')for(const key of Object.keys(value))traverse(value[key]);return value}
    const readSource=()=>{sourceTokens.length=0;lastSource=sourceRead(source,{traverse})}
    runner=Vue.effect(readSource,{scheduler(){sourceNotices.push(true)},onTrack:event=>sourceTokens.push(event)})
    function readTarget(){const frame=dependencies.begin(resolve);lastTarget=targetRead(target,frame.context);dependencies.commit(owner,frame)}
    readTarget()
    const encode=value=>value===undefined?'__undefined__':JSON.stringify(value)
    const snapshot=(name,sourcePending=false,targetPending=false)=>rows.push({name,source_pending:sourcePending,
      target_pending:targetPending,source_value:encode(lastSource),target_value:encode(lastTarget),
      equal:sourcePending===targetPending&&encode(lastSource)===encode(lastTarget)})
    snapshot('initial')
    function pair(operation){
      let s=source,t=target
      if(operation.alias){const saved=aliases.get(operation.alias);s=saved.source;t=saved.target}
      for(const key of operation.path??[]){s=s[key];t=t[key]}
      return {source:s,target:t}
    }
    for(const operation of spec.actions??[]){
      sourceNotices.length=0;targetNotices.length=0
      if(operation.type==='capture'){aliases.set(operation.name,pair(operation));continue}
      if(operation.type==='read'){runner();readTarget();snapshot(operation.name);continue}
      const value=pair(operation),key=operation.key
      let change
      if(operation.type==='set'||operation.type==='delete'){
        const oldLength=Array.isArray(value.target)?value.target.length:undefined,
          hadKey=Object.prototype.hasOwnProperty.call(value.target,key),oldValue=value.target[key],
          proposed=operation.alias_value?aliases.get(operation.alias_value):null,
          next=operation.undefined_value?undefined:structuredClone(operation.value)
        if(operation.type==='delete'){delete value.source[key];delete value.target[key]}
        else{
          value.source[key]=proposed?proposed.source:structuredClone(next)
          value.target[key]=proposed?proposed.target:next
          if(!spec.shallow||spec.reactive_fields?.includes(key)&&value.target===target)dependencies.markOwned(value.target[key])
        }
        change={type:operation.type,target:value.target,key,hadKey,oldValue,value:value.target[key],oldLength}
      }else if(operation.type==='splice'||operation.type==='splice-same'){
        const insertions=operation.type==='splice-same'?value.target.slice(operation.index,operation.index+operation.count):structuredClone(operation.values),
          sourceInsertions=operation.type==='splice-same'?value.source.slice(operation.index,operation.index+operation.count):structuredClone(operation.values),
          index=operation.index<0?Math.max(value.target.length+operation.index,0):Math.min(value.target.length,operation.index),
          deleted=value.target.slice(index,index+operation.count)
        value.source.splice(operation.index,operation.count,...sourceInsertions)
        value.target.splice(operation.index,operation.count,...insertions)
        if(!spec.shallow)for(const record of insertions)dependencies.markOwned(record)
        change={type:'splice',target:value.target,index,deleted,insertions}
      }else throw Error('unknown_fixture_operation')
      targetNotices.push(...dependencies.affected(change))
      snapshot(operation.name,sourceNotices.length>0,targetNotices.includes(owner))
      if(operation.flush){runner();readTarget();snapshot(operation.name+':committed')}
    }
    Vue.stop(runner)
    return {rows,all_equal:rows.every(row=>row.equal),production_admission:false,
      source_owner_scope_or_scheduler_proven:false}
  },{spec:input.spec,make:createIdentityDependencies.toString()})
  process.stdout.write(JSON.stringify(result))
}catch(error){process.stdout.write(JSON.stringify({error:error.message,production_admission:false}));process.exitCode=2}
finally{if(browser)await browser.close()}
