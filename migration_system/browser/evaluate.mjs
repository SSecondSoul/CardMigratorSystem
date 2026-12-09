import fs from 'node:fs'
import path from 'node:path'
import { createRequire } from 'node:module'
import puppeteer from 'puppeteer-core'
import { pixels } from './metrics.mjs'
import { emptyClassPolicy } from './empty-class-policy.mjs'
import { inspectTarget } from './target-syntax.mjs'
import { inspectSourceContracts } from './source-contracts.mjs'
import { sourceClassTokens,targetClassTokens } from './class-projection.mjs'
import {inlineImage,resourcePolicy} from './resource-policy.mjs'
import {nativeSelectPlan} from './native-select.mjs'
import {sourceScopedStylePlan} from './source-scoped-style.mjs'
import {prepareSingletonKeyArtifact} from './source-singleton-key.mjs'
import {randomInputPlan,installRandomInput} from './random-inputs.mjs'
import {sourceMethodReceiverPlan} from './source-method-receivers.mjs'
const input=JSON.parse(fs.readFileSync(0,'utf8')), require=createRequire(path.join(input.repository,'package.json'))
const {parse,compileStyle}=require('@vue/compiler-sfc'), babel=require('@babel/parser'), san=require('san')
const vueRuntime=fs.readFileSync(path.join(input.project,'frontend/node_modules/vue/dist/vue.global.js'),'utf8')
const sanRuntime=fs.readFileSync(require.resolve('san/dist/san.dev.js'),'utf8')
let runtimeInputPlan

function sourceFailure(code, kind, errors, baseOffset=0){
  const diagnostics=errors.slice(0,16).map(error=>{
    const relative=error.loc?.start?.offset??error.pos,exact=Number.isInteger(relative)
    const offset=Math.max(0,Math.min(code.length,baseOffset+(exact?relative:0))),prefix=code.slice(0,offset)
    return {code:kind,message:String(error.message??error).slice(0,800),
      location:{offset,line:prefix.split('\n').length,column:offset-prefix.lastIndexOf('\n')},
      location_precision:exact?'exact':baseOffset?'block_start':'document_start',
      excerpt:code.slice(Math.max(0,offset-70),Math.min(code.length,offset+170))}
  })
  return Object.assign(new Error(kind),{sourceDiagnostics:diagnostics})
}

function blocks(code,source=false){
  if(source){
    const {descriptor,errors}=parse(code)
    if(errors.length){
      const template=descriptor.template
      const inTemplate=template&&errors.every(e=>Number.isInteger(e.loc?.start?.offset)&&
        e.loc.start.offset>=template.loc.start.offset&&e.loc.start.offset<=template.loc.end.offset)
      throw sourceFailure(code,inTemplate?'source_template_syntax_error':'source_sfc_syntax_error',errors)
    }
    if(descriptor.scriptSetup||descriptor.script?.lang)throw new Error('unsupported_source_sfc')
    const script=descriptor.script?.content??'export default {}'
    let ast
    try{ast=babel.parse(script,{sourceType:'module'})}
    catch(error){throw sourceFailure(code,'source_script_syntax_error',[error],descriptor.script?.loc.start.offset??0)}
    if(ast.program.body.some(n=>n.type==='ImportDeclaration'))throw new Error('external_source_dependencies_unsupported')
    const exports=ast.program.body.filter(n=>n.type==='ExportDefaultDeclaration')
    const commonjs=ast.program.body.filter(n=>n.type==='ExpressionStatement'&&n.expression.type==='AssignmentExpression'&&
      n.expression.operator==='='&&n.expression.left.type==='MemberExpression'&&!n.expression.left.computed&&
      n.expression.left.object.type==='Identifier'&&n.expression.left.object.name==='module'&&
      n.expression.left.property.type==='Identifier'&&n.expression.left.property.name==='exports')
    if(ast.program.body.some(n=>n.type==='ExportNamedDeclaration'||n.type==='ExportAllDeclaration')||
      exports.length+commonjs.length!==1)throw new Error('unsupported_source_sfc')
    let browserScript
    if(exports.length){
      const exported=exports[0]
      browserScript=script.slice(0,exported.start)+'window.__definition = '+script.slice(exported.declaration.start)
    }else{
      // Legacy dataset SFCs also use a CommonJS Options object. Keep the source
      // unchanged on disk; provide module scope only inside the isolated browser.
      // Do not evaluate source in Node or resolve external require() dependencies.
      if(commonjs[0].expression.right.type!=='ObjectExpression')throw new Error('unsupported_source_sfc')
      browserScript='window.__definition = (() => { const module = {exports:{}}; const exports = module.exports;\n'+script+'\nreturn module.exports; })();'
    }
    if(descriptor.styles.some(s=>s.lang&&s.lang!=='css'))throw new Error('source_style_preprocessor_unsupported')
    const scoped=descriptor.styles.some(s=>s.scoped)
    const styles=descriptor.styles.map(s=>{const result=compileStyle({source:s.content,id:'data-v-cardmig',scoped:s.scoped});if(result.errors.length)throw new Error('source_css_compile_failed');return result.code})
    return {template:descriptor.template?.content??'',templateOffset:descriptor.template?.loc.start.offset??0,
      script:browserScript,style:styles.join('\n'),scoped}
  }
  // Reuse the SFC parser for outer block boundaries. A regex would truncate
  // the outer template at a nested <template s-if> closing tag.
  const {descriptor,errors}=parse(code)
  if(errors.length||!descriptor.template||!descriptor.script||descriptor.scriptSetup||descriptor.customBlocks.length)throw new Error('invalid_target_sfc')
  const script=descriptor.script.content,template=descriptor.template.content
  babel.parse(script,{sourceType:'unambiguous'})
  // Target template really goes through San's parser; no target script executes in Node.
  san.parseTemplate(template)
  return {template,script,style:descriptor.styles.map(s=>s.content).join('\n')}
}

function canonicalTemplate(template,source,templateOffset=0){
  const compiler=require('@vue/compiler-dom')
  const keyed=!source&&prepareSingletonKeyArtifact(input.source,input.code,require)
  if(keyed?.ownership_proven&&keyed.applied)template=parse(keyed.code).descriptor.template.content
  let ast
  try{ast=source?compiler.parse(template):san.parseTemplate(template)}
  catch(error){if(source)throw sourceFailure(input.source,'source_template_syntax_error',[error],templateOffset);throw error}
  // Preserve separators until adjacent text/interpolation segments are merged.
  function textNode(t){return {label:'#text:'+String(t),children:[]}}
  function mergeText(children){
    const result=[]
    for(const child of children){if(result.length&&child.label.startsWith('#text:')&&result.at(-1).label.startsWith('#text:'))result.at(-1).label+=child.label.slice(6);else result.push(child)}
    return result.map(child=>child.label.startsWith('#text:')?{...child,label:'#text:'+child.label.slice(6).replace(/\s+/g,' ').trim()}:child).filter(child=>child.label!=='#text:')
  }
  // San sometimes unwraps a single interpolation into its actual expression
  // (including TERTIARY=10). Only TEXT=7 is a list of literal/interpolation parts;
  // traversing arbitrary .segs would mislabel ternary branch strings as text.
  function sanText(expr){
    if(expr.type===1)return String(expr.value)
    if(expr.type===7)return expr.segs.map(part=>part.type===1?part.value:'@binding').join('')
    return '@binding'
  }
  const tokens=value=>String(value).split(/[\t\n\f\r ]+/).filter(Boolean)
  const classBindings={},literalAttributes={}
  const {isHTMLTag}=require('@vue/shared')
  const literalTextAttribute=name=>['title','alt','placeholder','role'].includes(name)
    ||/^(?:aria|data)-[a-z][a-z0-9-]*$/.test(name)&&!name.startsWith('data-v-')
  const selectPlan=!source&&nativeSelectPlan(input.source,input.code,require)
  const scopedStyle=!source&&sourceScopedStylePlan(input.source,input.code,require)
  const classValue=value=>[...new Set(tokens(value))].sort().join(' ')
  function mergedClasses(attrs){
    const values=attrs.filter(x=>x.startsWith('class=')).flatMap(x=>tokens(x.slice(6)))
    return [...new Set([...attrs.filter(x=>!x.startsWith('class=')),...(values.length?['class='+classValue(values.join(' '))]:[])])].sort()
  }
  // San stores elif/else nodes on their preceding if node, not in the ordinary
  // children array. Vue and SSM retain conditional branches as ordered siblings.
  // Expand every branch exactly once; do NOT drop conditions or flatten actual
  // element/template wrappers. Missing/extra branches must remain differences.
  function sanChildren(children){
    const result=[]
    for(const child of children??[]){
      const value=visit(child);if(value)result.push(value)
      result.push(...sanChildren(child.elses))
    }
    return result
  }
  function visit(node){
    if(source){
      if(node.type===2)return textNode(node.content)
      if(node.type===5)return {label:'#text:@binding',children:[]}
      if(node.type!==0&&node.type!==1)return null
      const attrs=(node.props??[]).flatMap(p=>{
        if(p.type===6)return [p.name+'='+(p.name==='class'?classValue(p.value?.content??''):String(p.value?.content??''))]
        // A literal native text attribute has no reactive dependency. Compare
        // its value, not Vue's ':' spelling. Components, Boolean properties,
        // class/style/value and arbitrary expressions are deliberately excluded.
        if(p.name==='bind'&&p.arg?.isStatic&&p.exp&&!p.modifiers.length
            &&isHTMLTag(node.tag)&&literalTextAttribute(p.arg.content)){
          try{const value=babel.parseExpression(p.exp.content)
            if(value.type==='StringLiteral'){
              literalAttributes[JSON.stringify([node.tag,p.arg.content,p.exp.content])]=value.value
              return [p.arg.content+'='+value.value]
            }
          }catch{/* Invalid or nonliteral expressions remain bindings. */}
        }
        const result=[p.name==='on'?'event:'+p.arg?.content:p.name==='bind'?'binding:'+p.arg?.content:p.name==='model'?'binding:value':'directive:'+p.name]
        if(p.name==='bind'&&p.arg?.content==='class'&&p.exp){
          const fixed=sourceClassTokens(p.exp.content,babel);classBindings[p.exp.content]=fixed
          if(fixed.length)result.push('class='+fixed.join(' '))
        }
        return result
      })
      return {label:node.type===0?'#root':node.tag+'|'+mergedClasses(attrs).join('|'),children:mergeText((node.children??[]).map(visit).filter(Boolean))}
    }
    if(node.textExpr)return textNode(sanText(node.textExpr))
    const attrs=(node.props??[]).flatMap(p=>{
      // Vue's scope attributes are compiler artifacts absent from Source AST.
      // Project only this freshly proved CSS/owner pair, never a data-v-* prefix
      // blanket waiver. Wrong CSS, missing/foreign/misplaced scope attributes
      // invalidate the proof and remain real template differences.
      if(scopedStyle?.ownership_proven&&scopedStyle.applied&&p.name===scopedStyle.scope_id)return []
      // Two San property bindings implement one Vue :value: live value plus
      // defaultValue reflecting the HTML attribute. Collapse only that exact
      // input expression alias in template representation; the real DOM,
      // default/reset state and all live controls remain strict observations.
      if(node.tagName==='input'&&p.name==='defaultValue'&&node.props.filter(v=>v.name==='value').length===1
          &&JSON.stringify(p.expr)===JSON.stringify(node.props.find(v=>v.name==='value').expr))return []
      // Exact alias only. The real checked/defaultChecked state, HTML checked
      // attribute, native click and reset are still strict browser observations.
      if(node.tagName==='input'&&p.name==='defaultChecked'&&node.props.filter(v=>v.name==='checked').length===1
          &&node.props.some(v=>v.name==='type'&&v.expr?.type===1&&['checkbox','radio'].includes(v.expr.value))
          &&JSON.stringify(p.expr)===JSON.stringify(node.props.find(v=>v.name==='checked').expr))return []
      if(['input','textarea','select'].includes(node.tagName)&&p.name==='VALUE'&&node.props.filter(v=>v.name==='value').length===1
          &&JSON.stringify(p.expr)===JSON.stringify(node.props.find(v=>v.name==='value').expr))return []
      if(p.name==='className'&&node.props.filter(v=>v.name==='class').length===1){
        const other=node.props.find(v=>v.name==='class').expr
        const alias=other?.type===5&&other.filters?.length===1&&other.filters[0].name?.paths?.length===1
          &&other.filters[0].name.paths[0].value==='_class'&&!other.filters[0].args?.length?other.expr:other
        if(JSON.stringify(p.expr)===JSON.stringify(alias))return []
      }
      if(p.expr?.type===1)return [p.name+'='+(p.name==='class'?classValue(p.expr.value):String(p.expr.value))]
      const result=['binding:'+p.name]
      if(p.name==='class'){const fixed=targetClassTokens(p.expr).join(' ');if(fixed)result.push('class='+fixed)}
      return result
    })
    for(const event of node.events??[])attrs.push('event:'+event.name)
    for(const [name,directive] of Object.entries(node.directives??{})){
      if(name==='ref'&&selectPlan?.hasHelper&&!selectPlan.edits.length&&selectPlan.refs.includes(directive.value?.value))continue
      attrs.push('directive:'+(name==='elif'?'else-if':name))
    }
    return {label:node.tagName?node.tagName+'|'+mergedClasses(attrs).join('|'):'#root',children:mergeText(sanChildren(node.children))}
  }
  const tree=visit(ast)
  return {tree,class_bindings:classBindings,literal_attributes:literalAttributes,
    normalization:'template_projection_v5_native_literal_text_attributes',
    ...(keyed?.ownership_proven&&keyed.applied?{single_keyed_child_projection:{source_path:keyed.source_path,
      source_key_expression:keyed.source_key_expression,ownership_proven:true,
      proof:keyed.proof,nan_key_epoch_supported:false}}:{}),
    ...(scopedStyle?.ownership_proven&&scopedStyle.applied?{scoped_style_projection:{scope_id:scopedStyle.scope_id,
      ownership_proven:true,kind:'source_sfc_compiler_scope_artifacts_v34'}}:{}),
    ...(source?{source_parser:'vue_compiler_dom_html_v1'}:{}),
    limitations:['binding_expression_equivalence_and_class_token_boundaries_are_checked_separately','component_expansion_not_in_template_ted']}
}

async function capture(browser,code,kind,actions,ready){
  const context=await browser.createBrowserContext(),page=await context.newPage()
  const errors=[],warnings=[],blocked=[];let overflow=false
  const remember=(array,value)=>{if(array.length<100)array.push(String(value).slice(0,1000));else overflow=true}
  page.on('pageerror',e=>remember(errors,e.message));page.on('console',msg=>{if(['warn','warning','error'].includes(msg.type()))remember(warnings,msg.text())})
  page.on('dialog',dialog=>dialog.dismiss());page.setDefaultTimeout(5000)
  await page.setViewport({width:input.browser.width,height:input.browser.height,deviceScaleFactor:1})
  await page.setRequestInterception(true)
  page.on('request',req=>{
    if(req.isInterceptResolutionHandled())return
    if(req.url()==='http://component.invalid/'&&req.isNavigationRequest()&&req.method()==='GET')return req.respond({status:200,contentType:'text/html',body:'<!doctype html><html><head><link rel="icon" href="data:,"></head><body><div id="mount"></div></body></html>'})
    const embedded=inlineImage(req.url(),req.resourceType(),req.method())
    if(embedded)return req.respond({status:200,...embedded})
    remember(blocked,req.url());return req.abort()
  })
  await page.evaluateOnNewDocument(()=>{
    window.__events=[];window.WebSocket=class{constructor(){throw Error('network_disabled')}}
    window.EventSource=class{constructor(){throw Error('network_disabled')}}
    Object.defineProperty(navigator,'serviceWorker',{value:undefined})
  })
  const begin=performance.now();await page.goto('http://component.invalid/',{waitUntil:'domcontentloaded'})
  const parts=blocks(code,kind==='vue')
  await page.addStyleTag({content:parts.style+'\n*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important}body{margin:8px;} '})
  await page.addScriptTag({content:kind==='vue'?vueRuntime:sanRuntime})
  if(runtimeInputPlan?.mode==='paired')await page.evaluate(installRandomInput,runtimeInputPlan.seed)
  // Prepare both isolated pages first. Source/Target must not obtain clocks
  // several seconds apart merely because screenshots used to run sequentially.
  // This waits on native time; it does NOT patch Date, timers or Source code.
  const scheduledNativeStart=await ready()
  await page.evaluate(at=>new Promise(resolve=>setTimeout(resolve,Math.max(0,at-Date.now()))),scheduledNativeStart)
  const nativeClockStart=await page.evaluate(()=>Date.now())
  try { if(kind==='vue'){
    await page.addScriptTag({content:parts.script})
    await page.evaluate(({template,props,scoped})=>{const definition={...window.__definition,template};if(scoped)definition.__scopeId='data-v-cardmig';const app=Vue.createApp(definition,props);window.__app=app;window.__instance=app.mount('#mount')},{template:parts.template,props:input.props,scoped:parts.scoped})
  } else {
    await page.evaluate(({script,template,props})=>{const module={exports:{}},exports=module.exports;const onlySan=(name)=>{if(name!=='san')throw Error('unsupported_require:'+name);return window.san};new Function('require','module','exports',script)(onlySan,module,exports);const Definition=module.exports.default??module.exports;const C=typeof Definition==='function'?Definition:san.defineComponent({...Definition,template});C.template=template;C.prototype.template=template;window.__instance=new C({data:props});window.__instance.attach(document.getElementById('mount'))},{...parts,props:input.props})
  }} catch(e){remember(errors,kind+'_render_failed:'+e.message)}
  await new Promise(r=>setTimeout(r,runtimeInputPlan?.effective_initial_settle_ms??input.browser.settle_ms))
  await page.evaluate(()=>document.fonts.ready)
  const snapshots=[]
  async function snapshot(name){return {name,...await page.evaluate(()=>{
    let count=0;const styles=[]
    function walk(n,p){if(++count>3000)throw Error('dom_node_limit');if(n.nodeType===3){const text=n.textContent.replace(/\s+/g,' ').trim();return text?{label:'#text:'+text,children:[]}:null}if(n.nodeType!==1)return null
      // Every element admitted by the existing 3000-node cap gets evidence;
      // never silently sample the first 300 elements of a complex page.
      if(styles.length>=3000)throw Error('style_capacity_exceeded')
      const css=getComputedStyle(n);styles.push({path:p,tag:n.tagName.toLowerCase(),text:n.textContent.slice(0,200),value:n.value??null,checked:n.checked??null,
        selected_values:n.tagName==='SELECT'&&n.multiple?Array.from(n.selectedOptions,o=>o.value):null,
        styles:Object.fromEntries(['color','backgroundColor','fontSize','fontFamily','fontWeight','marginTop','marginLeft','paddingTop','paddingLeft','width','height','display','position'].map(k=>[k,css[k]]))})
      const attributes=Object.fromEntries(Array.from(n.attributes).filter(a=>!a.name.startsWith('data-v-')&&!['id'].includes(a.name)).map(a=>[a.name,a.value]))
      const attrs=Object.entries(attributes).map(([name,value])=>name+'='+value).sort()
      // Style paths identify ELEMENT siblings, not indentation text/comments.
      // Nonempty text is still retained in the DOM tree and compared normally.
      let elementIndex=0
      return {label:n.tagName.toLowerCase()+'|'+attrs.join('|'),tag:n.tagName.toLowerCase(),attributes,children:Array.from(n.childNodes).map(c=>walk(c,c.nodeType===1?p+'.'+elementIndex++:p+'.text')).filter(Boolean)}
    }
    return {dom:walk(document.getElementById('mount'),'root'),styles}
  })}}
  snapshots.push(await snapshot('initial'))
  for(const action of actions){try{
    if(action.type==='click')await page.click(action.selector)
    else if(action.type==='input'){await page.$eval(action.selector,(el,value)=>{el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}))},action.value)}
    else if(action.type==='select')await page.select(action.selector,action.value)
    else if(action.type==='key'){await page.focus(action.selector);await page.keyboard.press(action.value)}
    else if(action.type==='drag'){const from=await page.$(action.selector),to=await page.$(action.target);if(!from||!to)throw Error('drag_element_missing');await from.dragAndDrop(to)}
    else throw Error('unsupported_interaction')
    await new Promise(r=>setTimeout(r,100))
    }catch(e){remember(errors,kind+'_interaction_failed:'+action.name+':'+e.message)}
    snapshots.push(await snapshot(action.name))
  }
  const png=await page.screenshot({type:'png',fullPage:false})
  const nativeClockEnd=await page.evaluate(()=>Date.now())
  const result={snapshots,png:Buffer.from(png).toString('base64'),errors,warnings,blocked_requests:blocked,evidence_overflow:overflow,render_ms:performance.now()-begin,url:'http://component.invalid/',storage:'fresh_context',resource_policy:resourcePolicy,evidence_limits:{dom_nodes:3000,styled_elements:3000,complete:true},
    ...(input.evaluation_inputs?{runtime_inputs:{...runtimeInputPlan,scheduled_native_start_ms:scheduledNativeStart,native_clock_start_ms:nativeClockStart,native_clock_end_ms:nativeClockEnd}}:{})}
  await context.close();return result
}

let browser
try{
  const sourceParts=blocks(input.source,true)
  const source=canonicalTemplate(sourceParts.template,true,sourceParts.templateOffset)
  if(input.action==='source-preflight'){process.stdout.write(JSON.stringify({status:'completed',source}));process.exit(0)}
  if(input.action==='source-contracts'){
    const result=inspectSourceContracts(input.source,require)
    process.stdout.write(JSON.stringify({...result,...(result.status==='blocked'?{error:'source_dynamic_key_contract_unsupported'}:{})}))
    process.exit(result.status==='blocked'?2:0)
  }
  if(input.action==='comparison-policy'){process.stdout.write(JSON.stringify({status:'completed',policy:emptyClassPolicy(input.source,input.code,require)}));process.exit(0)}
  const syntax=inspectTarget(input.code,require)
  if(syntax.status==='fail'){process.stdout.write(JSON.stringify({status:'target_compile_failed',diagnostic:'Target syntax checks failed; see structured locations.',syntax}));process.exit(0)}
  let target
  try{target=canonicalTemplate(blocks(input.code).template,false)}catch(e){process.stdout.write(JSON.stringify({status:'target_compile_failed',diagnostic:String(e.message).slice(0,250)}));process.exit(0)}
  if(input.action==='parse'){process.stdout.write(JSON.stringify({source,target}));process.exit(0)}
  runtimeInputPlan=randomInputPlan(input.source,input.code,require,input.evaluation_inputs)
  runtimeInputPlan.effective_initial_settle_ms=Math.max(input.browser.settle_ms,runtimeInputPlan.minimum_initial_settle_ms)
  runtimeInputPlan.capture_schedule='concurrent_ready_barrier_v1'
  browser=await puppeteer.launch({executablePath:input.executable,headless:true,args:['--disable-background-networking','--disable-extensions','--disable-sync']})
  const awaiting=[]
  const ready=()=>new Promise(resolve=>{awaiting.push(resolve);if(awaiting.length===2){
    const start=Math.ceil((Date.now()+300)/1000)*1000+100
    for(const release of awaiting)release(start)
  }})
  const [vue,sanResult]=await Promise.all([capture(browser,input.source,'vue',input.actions,ready),capture(browser,input.code,'san',input.actions,ready)])
  const image=pixels(Buffer.from(vue.png,'base64'),Buffer.from(sanResult.png,'base64'))
  process.stdout.write(JSON.stringify({status:'completed',source_ast:source,target_ast:target,vue,san:sanResult,image,
    source_method_receiver_findings:sourceMethodReceiverPlan(input.source,input.code,require).findings,
    comparison_policy:emptyClassPolicy(input.source,input.code,require),browser_version:await browser.version(),puppeteer_version:JSON.parse(fs.readFileSync(new URL('./node_modules/puppeteer-core/package.json',import.meta.url))).version,
    ...(input.evaluation_inputs?{comparison_runtime_inputs:runtimeInputPlan}:{})}))
}catch(e){process.stdout.write(JSON.stringify({status:'blocked',error:String(e.message).split('\n',1)[0].trim().slice(0,250),
  ...(e.sourceDiagnostics?{diagnostics:e.sourceDiagnostics}:{})}));process.exitCode=2}
finally{if(browser)await browser.close()}
