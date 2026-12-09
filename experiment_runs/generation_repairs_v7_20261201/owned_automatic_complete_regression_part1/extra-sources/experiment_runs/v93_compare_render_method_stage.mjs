// Native pinned Vue computed onTrack is an independent observation oracle.
// No Source instance lifecycle/render or production San artifact is generated.
import fs from 'node:fs'
import path from 'node:path'
import {createRequire} from 'node:module'
import {pathToFileURL,fileURLToPath} from 'node:url'
import {traceReadonly} from './v89_readonly_dependency_runtime_stage.mjs'
const input=JSON.parse(fs.readFileSync(0,'utf8'))
const engine=createRequire(path.join(input.project,'engine/package.json'))
const local=createRequire(path.join(input.project,'browser/package.json'))
const {compileReadonlyMethod}=await import(pathToFileURL(path.join(path.dirname(fileURLToPath(import.meta.url)),'v93_readonly_render_method_stage.cjs')).href)
let browser
try{
  const compiled=compileReadonlyMethod({source:input.source,code:input.code,name:input.name,route:input.route??[]})
  if(!compiled.eligible)throw Error(compiled.reason)
  const {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),
    script=parse(input.source).descriptor.script.content,ast=parser.parse(script,{sourceType:'unambiguous'}),
    exported=ast.program.body.find(n=>n.type==='ExportDefaultDeclaration')
  const sourceScript=exported?script.slice(0,exported.start)+'module.exports='+script.slice(exported.declaration.start):script
  browser=await local('puppeteer-core').launch({executablePath:input.executable,headless:true,
    args:['--disable-background-networking','--disable-extensions','--disable-sync']})
  const page=await browser.newPage()
  await page.setRequestInterception(true)
  page.on('request',r=>r.abort())
  await page.addScriptTag({content:fs.readFileSync(path.join(input.project,'frontend/node_modules/vue/dist/vue.global.js'),'utf8')})
  const result=await page.evaluate(({sourceScript,callback,state,name,traceCode,args,route})=>{
    const module={exports:{}}
    new Function('module','exports',sourceScript)(module,module.exports)
    let definition=module.exports;
    for(const tag of route){const key=Object.keys(definition.components??{}).find(k=>k.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()===tag);if(!key)throw Error('source_route_missing');definition=definition.components[key]}
    const keys=new Set(Object.keys(state)),aliases=new WeakMap(),tokens=[]
    function bind(value,path,ancestors=new Set()){
      if(!value||typeof value!=='object')return
      const list=aliases.get(value)??[];list.push(path);aliases.set(value,list)
      if(ancestors.has(value))return
      const next=new Set(ancestors);next.add(value)
      for(const key of Object.keys(value))bind(value[key],path.concat(Array.isArray(value)?Number(key):key),next)
    }
    bind(state,[])
    const proxy=Vue.reactive(state)
    for(const [method,fn] of Object.entries(definition.methods??{})){
      if(keys.has(method))throw Error('source_state_method_collision')
      Object.defineProperty(state,method,{value:fn.bind(proxy),configurable:true})
    }
    const value=Vue.computed(()=>definition.methods[name].apply(proxy,args),{onTrack(event){
      if(event.target===state&&!keys.has(event.key))return
      const paths=aliases.get(event.target)
      if(!paths)throw Error('native_tracker_unknown_object')
      if(typeof event.key==='symbol'){
        if(Array.isArray(event.target)&&String(event.key).includes('Array iterate')){
          for(const path of paths)tokens.push({path,kind:'iterate'});return
        }
        throw Error('native_tracker_unhandled_symbol')
      }
      if(event.type!=='get')throw Error('native_tracker_unhandled_read_kind:'+event.type)
      for(const path of paths)tokens.push(Array.isArray(event.target)&&event.key==='length'?{path,kind:'length'}:
        {path:path.concat(Array.isArray(event.target)&&/^\d+$/.test(String(event.key))?Number(event.key):event.key),kind:'value'})
    }})
    const sourceValue=JSON.parse(JSON.stringify(value.value))
    const rawState=Object.fromEntries([...keys].map(key=>[key,state[key]]))
    const invoke=new Function('return ('+callback+')')();
    const traced=new Function('return ('+traceCode+')')()(rawState,context=>invoke(context,...args))
    const canonical=rows=>[...new Set(rows.map(r=>JSON.stringify(r)))].sort()
    return {source_tokens:JSON.parse('['+canonical(tokens).join(',')+']'),
      traced_tokens:JSON.parse('['+canonical(traced.tokens).join(',')+']'),
      tokens_equal:JSON.stringify(canonical(tokens))===JSON.stringify(canonical(traced.tokens)),
      values_equal:JSON.stringify(sourceValue)===JSON.stringify(traced.value),
      source_value:sourceValue,traced_value:traced.value,
      production_admission:false,computed_cache_equivalence_proven:false}
  },{sourceScript,callback:compiled.callback,state:input.state,name:input.name,traceCode:traceReadonly.toString(),args:input.args??[],route:input.route??[]})
  process.stdout.write(JSON.stringify(result))
}catch(error){process.stdout.write(JSON.stringify({error:error.message,production_admission:false}));process.exitCode=2}
finally{if(browser)await browser.close()}
