// Parser-only, source-bound attribute repair. Never execute either component.
// Offsets refer to the original SFC, including static inline component templates.
import {nonNullableRootState} from './native-value.mjs'
import {nativeSelectPlan} from './native-select.mjs'
import {decodeStaticTemplate,mapTemplateEdit} from './template-literal-offsets.mjs'
import {nativePropertyEdits,nativeGraphContext} from './native-fidelity.mjs'
function walk(n, fn) {
  if (!n || typeof n !== 'object') return
  if (Array.isArray(n)) {n.forEach(x => walk(x, fn)); return}
  if (n.type) fn(n)
  for (const [k,v] of Object.entries(n)) if (!['loc','extra','comments','tokens'].includes(k)) walk(v, fn)
}
const key = p => !p.computed && (p.key?.name ?? p.key?.value)
export function templateRegions(code, require, source=false, {includeUneditable=false}={}) {
  const {descriptor} = require('@vue/compiler-sfc').parse(code), regions = []
  if (descriptor.template) regions.push({text:descriptor.template.content, offset:descriptor.template.loc.start.offset, outer:true,scope:'@outer'})
  if (!descriptor.script) return regions
  const base = descriptor.script.loc.start.offset
  try {
    const ast = require('@babel/parser').parse(descriptor.script.content, {sourceType:'unambiguous'})
    const parents = [], components = new Set(), identities=new Map()
    if(source){
      let moduleBound=false
      require('@babel/traverse').default(ast,{Program(p){moduleBound=!!p.scope.getBinding('module');p.stop()}})
      for(const statement of ast.program.body){
        if(statement.type==='ExportDefaultDeclaration'&&statement.declaration.type==='ObjectExpression')parents.push(statement.declaration)
        const n=statement.type==='ExpressionStatement'&&statement.expression
        if(!moduleBound&&n?.type==='AssignmentExpression'&&n.operator==='='&&n.left.type==='MemberExpression'
            &&!n.left.computed&&n.left.object.type==='Identifier'&&n.left.object.name==='module'
            &&n.left.property.name==='exports'&&n.right.type==='ObjectExpression')parents.push(n.right)
      }
    }
    walk(ast,n=>{
      if (n.type==='CallExpression' && n.callee.type==='MemberExpression' && !n.callee.computed &&
          n.callee.object.name==='san' && n.callee.property.name==='defineComponent' && n.arguments[0]?.type==='ObjectExpression') components.add(n.arguments[0])
      if (n.type==='VariableDeclarator' && n.id.type==='Identifier') {
        const object=n.init?.type==='ObjectExpression'?n.init:n.init?.type==='CallExpression'?n.init.arguments[0]:null
        if (object?.type==='ObjectExpression') identities.set(object,n.id.name)
      }
    })
    walk(ast, n => {
      if (n.type === 'AssignmentExpression' && n.operator === '=' && n.left.type === 'MemberExpression' &&
          !n.left.computed && n.left.object.name === 'module' && n.left.property.name === 'exports' &&
          n.right.type === 'CallExpression' && n.right.callee.type === 'MemberExpression' &&
          !n.right.callee.computed && n.right.callee.object.name === 'san' && n.right.callee.property.name === 'defineComponent' &&
          n.right.arguments.length === 1 && n.right.arguments[0].type === 'ObjectExpression') parents.push(n.right.arguments[0])
      if (n.type !== 'ObjectExpression') return
      if (!source && !components.has(n)) return
      const p = n.properties.filter(p => key(p) === 'template')
      if (p.length !== 1 || p[0].type !== 'ObjectProperty') return
      const v = p[0].value, name=n.properties.filter(p=>key(p)==='name'),
        scope=name.length===1&&name[0].value?.type==='StringLiteral'?name[0].value.value:identities.get(n)
      if (!scope) return
      const rawTemplate=code.slice(base+v.start+1,base+v.end-1)
      const cooked=v.type==='TemplateLiteral'&&!v.expressions.length?v.quasis[0].value.cooked:
        v.type==='StringLiteral'?v.value:null
      if(typeof cooked!=='string')return
      const common={text:cooked,offset:base+v.start+1,owner:n,scriptOffset:base,scope}
      if(source){regions.push(common);return}
      const quote=code[base+v.start],decoded=decodeStaticTemplate(rawTemplate,cooked,quote)
      if(decoded)regions.push({...common,literalMap:decoded.map,literalQuote:quote,literalMapped:rawTemplate!==cooked})
      else if(includeUneditable)regions.push({...common,uneditable:true})
    })
    if (parents.length === 1 && regions[0]?.outer) Object.assign(regions[0],{owner:parents[0],scriptOffset:base})
  } catch { /* Keep outer template diagnostics even when the script is broken. */ }
  return regions
}
function nodes(region, require) {
  const result = []
  function visit(n, path) {
    let i = 0
    for (const child of n.children ?? []) if (child.type === 1) {
      const p = path+'/'+child.tag+'['+i+++']'
      result.push({node:child,path:p}); visit(child,p)
    }
  }
  visit(require('@vue/compiler-dom').parse(region.text,{onError(){}}),'')
  return result
}
export function attributeDiagnostics(code, require) {
  const result = [], san = require('san'),compiler=require('@vue/compiler-dom')
  const location=(region,at)=>{
    const mapped=region.literalMap?region.literalMap[at]:at
    return region.uneditable||mapped==null?{offset:region.offset,precision:'template_block_start'}:
      {offset:region.offset+mapped,precision:'exact'}
  }
  const regions=templateRegions(code,require,false,{includeUneditable:true})
  // San can accept the prefix preceding an unterminated quoted attribute.
  // Diagnose that lexical EOF explicitly, using the HTML-aware parser so void
  // elements do NOT acquire an XML-style closing-tag requirement. Optional
  // HTML end tags and unrelated Vue-only diagnostics are not tightened here.
  for(const region of regions)try{
    compiler.parse(region.text,{onError:error=>{
      if(error.code===compiler.ErrorCodes.EOF_IN_TAG)result.push({
        message:'Incomplete HTML tag or quoted attribute: '+error.message,
        ...location(region,error.loc?.start.offset??region.text.length),attribute:'#html'})
    }})
  }catch{/* Existing San diagnostics still handle other unsupported syntax. */}
  for (const region of regions) for (const {node} of nodes(region,require)) {
    for (const p of node.props) {
      if (p.type===7) {
        result.push({message:'Vue directive '+p.loc.source+' remains in a San component template.',...location(region,p.loc.start.offset),attribute:p.loc.source.split(/[=\s]/)[0]})
        continue
      }
      if (p.type !== 6 || !/^(on-|s-(for|if|elif)$)/.test(p.name)) continue
      try {san.parseTemplate((p.name==='s-elif'?'<div s-if="true"></div>':'')+'<div '+p.loc.source+'></div>')}
      catch (e) {result.push({message:String(e.message),...location(region,p.loc.start.offset),attribute:p.name})}
    }
    for (const p of node.props) if (p.type===6 && p.value && !p.name.startsWith('on-') && !p.name.startsWith('s-'))
      try {san.parseTemplate('<div '+p.loc.source+'></div>')}
      catch (e) {result.push({message:String(e.message),...location(region,p.loc.start.offset),attribute:p.name})}
    for (const c of node.children??[]) if (c.type===5)
      try {san.parseTemplate('<div>'+c.loc.source+'</div>')}
      catch (e) {result.push({message:String(e.message),...location(region,c.loc.start.offset),attribute:'#interpolation'})}
  }
  return result
}
function expression(text, require, target=false, ownedMethods=null) {
  const babel = require('@babel/parser'), t = require('@babel/types'), generate = require('@babel/generator').default
  let n = babel.parseExpression(text)
  function convert(v) {
    if (!v || typeof v !== 'object') return v
    if (Array.isArray(v)) return v.map(convert)
    if(target&&ownedMethods&&v.type==='CallExpression'&&!v.optional&&v.callee.type==='MemberExpression'
        &&!v.callee.computed&&v.callee.object.type==='ThisExpression'&&ownedMethods.has(v.callee.property.name))
      return t.callExpression(t.identifier(v.callee.property.name),v.arguments.map(convert))
    if (target && v.type === 'CallExpression' && !v.optional && v.arguments.length === 1 &&
        v.arguments[0].type === 'StringLiteral' && /^[A-Za-z_$][\w$]*$/.test(v.arguments[0].value) &&
        v.callee.type === 'MemberExpression' && !v.callee.computed && v.callee.property.name === 'get' &&
        v.callee.object.type === 'MemberExpression' && !v.callee.object.computed &&
        v.callee.object.property.name === 'data' && v.callee.object.object.type === 'ThisExpression')
      return t.identifier(v.arguments[0].value)
    const out = {...v}
    delete out.extra
    for (const [k,x] of Object.entries(v)) if (x && typeof x === 'object' && !['loc','extra'].includes(k)) out[k] = convert(x)
    return out
  }
  n=convert(n)
  return generate(n,{compact:true,comments:false,jsescOption:{quotes:'single',minimal:true}}).code
}
const rawAttr = (node,name) => node.props.filter(p => p.type===6 && p.name===name)
const sourceAttr = (node,name,arg) => node.props.filter(p => p.type===7 && p.name===name && (arg===undefined || p.arg?.content===arg))
// Grammar-bound whitespace handling; never erase whitespace inside an unknown
// expression ("foo bar" must not accidentally become the identifier foobar).
const nativeValueBinding = text => {
  const one=/^\s*{{\s*([A-Za-z_$][\w$]*)\s*}}\s*$/.exec(text??'')
  if(one)return {field:one[1],twoWay:false}
  const two=/^\s*{=\s*([A-Za-z_$][\w$]*)\s*=}\s*$/.exec(text??'')
  return two?{field:two[1],twoWay:true}:null
}
const nativeFidelityTags=new Set('div section main header footer article aside nav span p h1 h2 h3 h4 h5 h6 label input button select option textarea form ul ol li table thead tbody tr th td a img br strong em i b small'.split(' '))
function ownsNative(region,node){
  if(!region.owner||node.ns!==0||!nativeFidelityTags.has(node.tag))return false
  if(region.owner.properties.some(p=>!key(p)||['mixins','extends','setup'].includes(key(p))))return false
  const options=region.owner.properties.filter(p=>key(p)==='components')
  if(options.length>1)return false
  if(!options.length)return true
  const object=options[0].value
  return object?.type==='ObjectExpression'&&object.properties.every(p=>key(p)&&key(p)!==node.tag)
}
// Only remove a template method receiver when the same callable is declared on
// both owners, is not state/prop/computed/loop-shadowed, and is not a San API.
// This does not certify the helper body; the ordinary source contract and
// candidate retest still have to prove its behavior after syntax is unblocked.
function ownedTemplateMethods(source,target,aliases){
  const none=new Set(),one=(o,n)=>{const ps=o?.properties?.filter(p=>key(p)===n)??[];return ps.length===1?ps[0]:null}
  const callable=p=>p?.type==='ObjectMethod'&&p.kind==='method'?p:
    p?.type==='ObjectProperty'&&p.value?.type==='FunctionExpression'?p.value:null
  const plain=o=>o?.type==='ObjectExpression'&&o.properties.every(p=>typeof key(p)==='string')
  if(!plain(source)||!plain(target)||!plain(one(source,'methods')?.value))return none
  function fields(o,vue){
    const out=new Set()
    for(const option of [vue?'props':'dataTypes','computed']){
      const ps=o.properties.filter(p=>key(p)===option);if(ps.length>1)return null;if(!ps.length)continue
      const value=ps[0].value
      if(vue&&option==='props'&&value?.type==='ArrayExpression'){
        if(value.elements.some(p=>p?.type!=='StringLiteral'))return null
        value.elements.forEach(p=>out.add(p.value))
      }else{if(!plain(value))return null;value.properties.forEach(p=>out.add(key(p)))}
    }
    const factories=o.properties.filter(p=>key(p)===(vue?'data':'initData'))
    if(factories.length>1)return null
    if(factories.length){
      const fn=callable(factories[0]);if(!fn||fn.async||fn.generator)return null
      const returns=fn.body.body.filter(p=>p.type==='ReturnStatement')
      if(returns.length!==1||!plain(returns[0].argument))return null
      returns[0].argument.properties.forEach(p=>out.add(key(p)))
    }
    return out
  }
  const a=fields(source,true),b=fields(target,false),methods=one(source,'methods').value
  if(!a||!b)return none
  const reserved=new Set(['data','watch','fire','ref','slot','attach','detach','dispose','initData','inited',
    'compiled','created','attached','updated','detached','disposed','template','components','computed',
    'dataTypes','filters','messages','constructor','prototype','__proto__'])
  for(const p of methods.properties){
    const name=key(p),left=callable(p),right=callable(one(target,name))
    if(!name||reserved.has(name)||a.has(name)||b.has(name)||aliases.has(name)
        ||methods.properties.filter(p=>key(p)===name).length!==1||!left||!right
        ||left.async||right.async||left.generator||right.generator
        ||left.params.length!==right.params.length
        ||[...left.params,...right.params].some(p=>p.type!=='Identifier'))continue
    none.add(name)
  }
  return none
}
function structuralSignature(node,require,source){
  const parts=[]
  for(const p of node.props??[]){
    const name=source?(p.type===7?p.name:null):(p.type===6&&p.name.startsWith('s-')?p.name.slice(2):null)
    if(!['if','else-if','elif','else','for'].includes(name))continue
    const raw=source?p.exp?.content:p.value?.content
    if(name==='else'){parts.push('else');continue}
    if(name==='for'){
      const m=/^\s*\(?\s*([\w$]+)(?:\s*,\s*([\w$]+))?\s*\)?\s+in\s+([\s\S]+?)(?:\s+trackby\s+([\s\S]+))?\s*$/.exec(raw??'')
      if(!m)return null
      const keys=source?sourceAttr(node,'bind','key'):[],track=source?keys[0]?.exp?.content:m[4]
      if(keys.length>1)return null
      parts.push('for:'+m[1]+','+(m[2]??'')+' in '+expression(m[3],require,!source)+(track?' key:'+expression(track,require,!source):''))
    }else{
      const exp=source?raw:/^\s*{{([\s\S]+)}}\s*$/.exec(raw??'')?.[1]??raw
      parts.push((name==='elif'?'else-if':name)+':'+expression(exp??'',require,!source))
    }
  }
  return parts.sort().join('|')
}
// Restore one misplaced, byte-identical native subtree, not the source template.
// A unique full subtree match plus an otherwise identical ordered topology maps
// the expected parent and adjacent sibling. Dynamic/interactive ancestor scopes
// and any ambiguity are refused. Candidate quality is still evaluated normally.
export function sourceSingleReparentEdits(source,code,require){
  const plans=[],sources=templateRegions(source,require,true),parse=require('@vue/compiler-dom').parse
  const elements=n=>(n.children??[]).filter(c=>c.type===1)
  const emptyText=n=>(n.children??[]).every(c=>c.type===1||(c.type===2&&!c.content.trim()))
  const pure=text=>{
    const canonical=expression(text,require)
    let valid=true
    walk(require('@babel/parser').parseExpression(canonical),n=>{
      if(['CallExpression','OptionalCallExpression','NewExpression','AssignmentExpression','UpdateExpression',
          'AwaitExpression','YieldExpression','TaggedTemplateExpression','FunctionExpression','ArrowFunctionExpression']
          .includes(n.type))valid=false
    })
    return valid?canonical:null
  }
  for(const region of templateRegions(code,require)){
    if(region.literalMapped)continue
    const matches=sources.filter(s=>s.scope===region.scope)
    if(matches.length!==1)continue
    const original=matches[0]
    try{
      const roots=[parse(original.text),parse(region.text)]
      if(elements(roots[0]).length!==1||elements(roots[1]).length!==1)continue
      function attrs(node,side){
        const r=side?region:original
        if(!ownsNative(r,node))return null
        const values=[],seen=new Set()
        for(const p of node.props){
          if(!side&&p.type===7){
            if(['if','else-if','else','for'].includes(p.name))continue
            if(p.name!=='bind'||!p.arg?.isStatic||!p.exp||p.modifiers.length)return null
            const name=p.arg.content
            if(name==='key'&&sourceAttr(node,'for').length===1)continue
            if(seen.has(name)||['ref','is','slot','innerHTML','textContent'].includes(name))return null
            seen.add(name)
            const value=pure(p.exp.content);if(value===null)return null
            values.push(['bound',name,value]);continue
          }
          if(p.type!==6)return null
          if(side&&['s-if','s-elif','s-else','s-for'].includes(p.name))continue
          if(/^(on-|s-|v-|@|:)/.test(p.name)||['ref','is','slot','innerHTML','textContent'].includes(p.name)
              ||seen.has(p.name))return null
          seen.add(p.name)
          const raw=p.value?.content??null,full=side&&/^\s*{{([\s\S]+)}}\s*$/.exec(raw??'')
          if(full){const value=pure(expression(full[1],require,true));if(value===null)return null
            values.push(['bound',p.name,value])}
          else{if(raw&&(/{{|{=/.test(raw)))return null;values.push(['literal',p.name,raw])}
        }
        return values.sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b)))
      }
      function full(node,side){
        const properties=attrs(node,side);if(properties===null)return null
        const signature=structuralSignature(node,require,!side);if(signature===null)return null
        const content=[]
        for(const child of node.children??[]){
          if(child.type===1){const value=full(child,side);if(value===null)return null;content.push(value)}
          else if(child.type===2)content.push(['text',child.content])
          else if(child.type===5){const value=pure(expression(child.content.content,require,!!side))
            if(value===null)return null;content.push(['expression',value])}
          else return null
        }
        return [node.tag,signature,properties,content]
      }
      function rows(root){
        const result=[]
        function visit(parent){for(const node of elements(parent)){result.push({node,parent});visit(node)}}
        visit(root);return result
      }
      const left=rows(roots[0]),right=rows(roots[1]),leftParents=new Map(left.map(r=>[r.node,r.parent])),
        rightParents=new Map(right.map(r=>[r.node,r.parent]))
      if(left.length+right.length>1500)continue
      function signatures(records,side){
        const map=new Map()
        for(const {node} of records){const value=full(node,side);if(value===null)continue
          const text=JSON.stringify(value);if(!map.has(text))map.set(text,[]);map.get(text).push(node)}
        return map
      }
      const a=signatures(left,0),b=signatures(right,1),possibilities=[]
      for(const [signature,aa] of a){
        const bb=b.get(signature)
        if(aa.length!==1||bb?.length!==1)continue
        const x=aa[0],y=bb[0],mapping=new Map()
        function same(ln,rn){
          if(ln.type!==rn.type||ln.tag!==rn.tag)return false
          if(ln.type===1&&structuralSignature(ln,require,true)!==structuralSignature(rn,require,false))return false
          mapping.set(ln,rn)
          const lc=elements(ln).filter(n=>n!==x),rc=elements(rn).filter(n=>n!==y)
          return lc.length===rc.length&&lc.every((n,i)=>same(n,rc[i]))
        }
        if(!same(roots[0],roots[1]))continue
        const sourceParent=leftParents.get(x),oldParent=rightParents.get(y),newParent=mapping.get(sourceParent)
        if(!newParent||newParent===oldParent||newParent.type!==1||oldParent.type!==1||newParent.isSelfClosing)continue
        if(!emptyText(sourceParent)||!emptyText(oldParent)||!emptyText(newParent))continue
        // No instance/loop aliases, event bubbling, or conditional context may
        // be changed across the move. Match both ancestor chains to the source.
        let valid=true
        const reverse=new Map([...mapping].map(([l,r])=>[r,l]))
        for(const start of [newParent,oldParent]){
          for(let n=start;n?.type===1;n=rightParents.get(n)){
            const sourceNode=reverse.get(n)
            if(!sourceNode||structuralSignature(sourceNode,require,true)!==''||structuralSignature(n,require,false)!==''
                ||JSON.stringify(attrs(sourceNode,0))!==JSON.stringify(attrs(n,1))||attrs(n,1)===null){valid=false;break}
          }
        }
        if(!valid)continue
        const sourceSiblings=elements(sourceParent),next=sourceSiblings[sourceSiblings.indexOf(x)+1]
        // Never split a v-if / v-else chain or move a loop's alias scope.
        if(sourceAttr(x,'for').length||rawAttr(y,'s-for').length
            ||sourceAttr(x,'else').length||sourceAttr(x,'else-if').length
            ||(next&&(sourceAttr(next,'else').length||sourceAttr(next,'else-if').length)))continue
        let at
        if(next){const targetNext=mapping.get(next)
          if(!targetNext||rightParents.get(targetNext)!==newParent)continue
          at=targetNext.loc.start.offset
        }else{
          const close=new RegExp('</'+newParent.tag+'\\s*>$','i').exec(newParent.loc.source)
          if(!close)continue
          at=newParent.loc.end.offset-close[0].length
        }
        if(at>=y.loc.start.offset&&at<=y.loc.end.offset)continue
        possibilities.push([
          {start:region.offset+y.loc.start.offset,end:region.offset+y.loc.end.offset,replacement:'',
            rule:'source_proven_single_subtree_reparent_v18'},
          {start:region.offset+at,end:region.offset+at,replacement:y.loc.source,
            rule:'source_proven_single_subtree_reparent_v18'}])
      }
      if(possibilities.length===1)plans.push(...possibilities[0])
    }catch{/* Malformed or unsupported input keeps its ordinary blocking diagnostic. */}
  }
  return plans
}
// Remove only generated, attribute-free text spans whose conceptual removal
// uniquely reproduces the complete source parent's child stream. All literal
// text/interpolation bytes and all actual controls/elements remain untouched.
function textSpanEdits(source,code,require){
  const edits=[],sources=templateRegions(source,require,true)
  for(const region of templateRegions(code,require)){
    const candidates=sources.filter(s=>s.scope===region.scope);if(candidates.length!==1)continue
    const expected=nodes(candidates[0],require),actual=nodes(region,require)
    const sourceMap=new Map(expected.map(r=>[r.path,r.node])),targetMap=new Map(actual.map(r=>[r.path,r.node]))
    const stream=(children,sourceSide,unwrap=new Set())=>{
      const parts=[]
      const pushText=text=>{if(parts.at(-1)?.startsWith('T:'))parts[parts.length-1]+=text;else parts.push('T:'+text)}
      const visit=n=>{
        if(n.type===2){pushText(n.content.replace(/\s+/g,' '));return}
        if(n.type===5){pushText('@{'+expression(n.content.content,require,!sourceSide)+'}');return}
        if(n.type!==1)return
        if(unwrap.has(n)){n.children.forEach(visit);return}
        const signature=structuralSignature(n,require,sourceSide)
        if(signature===null)throw Error('unresolved_child_scope')
        parts.push('E:'+n.tag+'|'+signature)
      }
      children.forEach(visit)
      return parts.filter(p=>!/^T:\s*$/.test(p)).map(p=>p.startsWith('T:')?p.trimEnd():p).join('\n')
    }
    for(const row of actual){
      const target=row.node,src=sourceMap.get(row.path)
      if(!src||src.tag!==target.tag||!ownsNative(region,target)||['option','select','textarea','pre'].includes(target.tag))continue
      try{
        let route=row.path,owned=true
        while(route){const a=sourceMap.get(route),b=targetMap.get(route)
          const wanted=a&&structuralSignature(a,require,true),actualScope=b&&structuralSignature(b,require,false)
          const opaque=a?.props.some(p=>p.type===7&&(['html','text','pre','slot'].includes(p.name)
            ||p.name==='bind'&&(!p.arg||!p.arg.isStatic)))
          if(!a||!b||a.tag!==b.tag||!ownsNative(candidates[0],a)||!ownsNative(region,b)||opaque||wanted===null||actualScope===null||wanted!==actualScope){owned=false;break}
          route=route.slice(0,route.lastIndexOf('/'))
        }
        if(!owned)continue
        const possible=target.children.filter(n=>n.type===1&&n.tag==='span'&&n.ns===0&&!n.props.length
          &&n.children.length&&n.children.every(c=>[2,5].includes(c.type))&&ownsNative(region,n))
        if(!possible.length||possible.length>6)continue
        const wanted=stream(src.children,true)
        if(stream(target.children,false)===wanted)continue
        const matches=[]
        for(let mask=1;mask<(1<<possible.length);mask++){
          const selected=possible.filter((_,i)=>mask&(1<<i))
          if(stream(target.children,false,new Set(selected))===wanted)matches.push(selected)
          if(matches.length>1)break
        }
        if(matches.length!==1)continue
        for(const span of matches[0]){
          const raw=span.loc.source,open=/^<span\s*>/.exec(raw),close=/<\/span\s*>$/.exec(raw)
          if(!open||!close)continue
          const start=region.offset+span.loc.start.offset
          edits.push({start,end:start+open[0].length,replacement:'',rule:'source_text_only_span_unwrap_v1'},
            {start:start+close.index,end:start+raw.length,replacement:'',rule:'source_text_only_span_unwrap_v1'})
        }
      }catch{/* Unknown expressions/scopes do not establish ownership. */}
    }
  }
  return edits
}
function classExpr(p,require) {
  const e = require('@babel/parser').parseExpression(p.exp.content), t = require('@babel/types')
  if (e.type === 'ObjectExpression' && e.properties.length === 1) {
    const v=e.properties[0], name=key(v)
    if (v.type === 'ObjectProperty' && typeof name === 'string' && /^[-\w]+$/.test(name))
      return expression(require('@babel/generator').default(t.conditionalExpression(v.value,t.stringLiteral(name),t.stringLiteral(''))).code,require)
  }
  return expression(p.exp.content,require)
}
// A static string passed to a component is NOT the same as Vue :prop="250"
// or :prop="false". Recover only exact literals, owned registrations, declared
// matching prop types and unchanged template scope. Native HTML is excluded.
function componentLiteralEdits(source,code,require){
  const edits=[],t=require('@babel/types'),babel=require('@babel/parser'),shared=require('@vue/shared')
  const {one,safe,registered,sourceParent}=require('./migration_pipeline/utils/source_render_call_semantics.cjs')
  const {parentOf}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const tagName=s=>s.replace(/([A-Z]+)([A-Z][a-z])/g,'$1-$2').replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()
  function graph(text,target){
    const part=require('@vue/compiler-sfc').parse(text)
    if(part.errors.length||!part.descriptor.script||part.descriptor.scriptSetup)return null
    const ast=babel.parse(part.descriptor.script.content,{sourceType:'unambiguous'}),root=target?parentOf(ast):sourceParent(ast)
    if(!safe(root)||['mixins','extends','setup'].some(k=>one(root,k)))return null
    let scope;require('@babel/traverse').default(ast,{Program(p){scope=p.scope;p.stop()}})
    const cjs=ast.program.body.some(s=>t.isExpressionStatement(s)&&t.isAssignmentExpression(s.expression)
      &&t.isMemberExpression(s.expression.left)&&s.expression.left.object.name==='module')
    if(cjs&&scope.getBinding('module'))return null
    if(target){
      const binding=scope.getBinding('san'),n=binding?.path?.node?.init
      if(binding?.kind!=='const'||!binding.constant||scope.getBinding('require')||!t.isCallExpression(n)
          ||!t.isIdentifier(n.callee,{name:'require'})||n.arguments.length!==1||!t.isStringLiteral(n.arguments[0],{value:'san'}))return null
    }
    const owners=new Map();function visit(o,depth=0){
      if(owners.has(o.start)||depth>12||owners.size>32)return
      owners.set(o.start,o);const registry=one(o,'components')?.value
      if(!safe(registry))return
      for(const p of registry.properties){const child=registered(ast,o,tagName(key(p)),target);if(child)visit(child.object,depth+1)}
    };visit(root)
    return {scope,child(owner,tag){const o=owners.get(owner?.start);return o&&registered(ast,o,tag,target)}}
  }
  let sg,tg;try{sg=graph(source,false);tg=graph(code,true)}catch{return edits}
  if(!sg||!tg)return edits
  const sources=templateRegions(source,require,true)
  for(const region of templateRegions(code,require)){
    const matches=sources.filter(r=>r.scope===region.scope);if(matches.length!==1)continue
    const expected=nodes(matches[0],require),actual=nodes(region,require)
    for(const row of actual){
      const node=row.node;if(shared.isHTMLTag(node.tag)||shared.isSVGTag(node.tag)||node.tag==='component')continue
      const srcs=expected.filter(r=>r.path===row.path&&r.node.tag===node.tag);if(srcs.length!==1)continue
      const src=srcs[0].node,a=sg.child(matches[0].owner,node.tag),b=tg.child(region.owner,node.tag)
      if(!a||!b)continue
      let owned=true,route=row.path
      try{while(route){
        const x=expected.filter(r=>r.path===route),y=actual.filter(r=>r.path===route)
        const left=x.length===1&&structuralSignature(x[0].node,require,true),right=y.length===1&&structuralSignature(y[0].node,require,false)
        if(x.length!==1||y.length!==1||x[0].node.tag!==y[0].node.tag
            ||route!==row.path&&(!ownsNative(matches[0],x[0].node)||!ownsNative(region,y[0].node))
            ||x[0].node.props.some(p=>p.type===7&&(['html','text','pre','slot'].includes(p.name)
              ||p.name==='bind'&&(!p.arg||!p.arg.isStatic)))
            ||left===null||right===null||left!==right){owned=false;break}
        route=route.slice(0,route.lastIndexOf('/'))
      }}catch{owned=false}
      if(!owned)continue
      const props=one(a.object,'props')?.value,types=one(b.object,'dataTypes')?.value
      const arrayProps=t.isArrayExpression(props)&&props.elements.every(p=>t.isStringLiteral(p))
        &&new Set(props.elements.map(p=>p.value)).size===props.elements.length
      if((!safe(props)&&!arrayProps)||!safe(types))continue
      for(const attr of node.props){
        if(attr.type!==6||!attr.value||!/^[A-Za-z_$][\w$-]*$/.test(attr.name)||rawAttr(node,attr.name).length!==1)continue
        const bindings=sourceAttr(src,'bind',attr.name),name=shared.camelize(attr.name)
        if(bindings.length!==1||bindings[0].modifiers.length||!bindings[0].arg?.isStatic||rawAttr(src,attr.name).length)continue
        let value;try{value=babel.parseExpression(bindings[0].exp.content)}catch{continue}
        const number=t.isNumericLiteral(value)?value.value:t.isUnaryExpression(value,{operator:'-'})&&t.isNumericLiteral(value.argument)?-value.argument.value:null
        const type=number!==null&&Number.isFinite(number)?'Number':t.isBooleanLiteral(value)?'Boolean':null
        if(!type)continue
        if(arrayProps){if(!props.elements.some(p=>p.value===name))continue}
        else{
          const declaration=one(props,name)?.value,declared=t.isIdentifier(declaration)?declaration:one(declaration,'type')?.value
          if(sg.scope.getBinding(type)||!t.isIdentifier(declared,{name:type}))continue
        }
        const actualType=one(types,name)?.value
        if(!t.isMemberExpression(actualType)||actualType.computed||!t.isIdentifier(actualType.object)
            ||!t.isIdentifier(actualType.property,{name:type==='Number'?'number':'bool'}))continue
        const binding=b.path.scope.getBinding(actualType.object.name),init=binding?.path?.node?.init
        if(binding?.kind!=='const'||!binding.constant||!t.isMemberExpression(init)||init.computed
            ||!t.isIdentifier(init.object,{name:'san'})||!t.isIdentifier(init.property,{name:'DataTypes'}))continue
        const q=attr.value.loc.source[0],literal=type==='Number'?String(number):String(value.value)
        if(!['"',"'"].includes(q)||attr.value.content!==literal||attr.value.loc.source.slice(1,-1)!==literal)continue
        const replacement=attr.name+'='+q+'{{'+expression(bindings[0].exp.content,require)+'}}'+q
        try{require('san').parseTemplate('<div '+replacement+'></div>')}catch{continue}
        edits.push({start:region.offset+attr.loc.start.offset,end:region.offset+attr.loc.end.offset,replacement,
          rule:'source_registered_component_typed_literal_binding_v1'})
      }
    }
  }
  return edits
}
// Only an invented constant-true condition on a single owned native root.
// Do not ignore conditional scope in comparisons: physically repair the extra
// directive, then the ordinary source-scope proofs can run on the new bytes.
function trueRootConditionEdits(source,code,require){
  const edits=[],sources=templateRegions(source,require,true).filter(r=>r.outer),targets=templateRegions(code,require).filter(r=>r.outer)
  if(sources.length!==1||targets.length!==1)return edits
  const a=sources[0],b=targets[0],dom=require('@vue/compiler-dom')
  let x,y;try{x=dom.parse(a.text);y=dom.parse(b.text)}catch{return edits}
  const root=n=>{const live=n.children.filter(c=>c.type!==3&&!(c.type===2&&!c.content.trim()));return live.length===1&&live[0].type===1?live[0]:null}
  const src=root(x),dst=root(y)
  if(!src||!dst||src.tag!==dst.tag||!ownsNative(a,src)||!ownsNative(b,dst)
      ||src.props.some(p=>p.type===7&&(['if','else-if','else','for','html','text','pre','slot'].includes(p.name)
        ||p.name==='bind'&&(!p.arg||!p.arg.isStatic))))return edits
  const directives=dst.props.filter(p=>p.type===6&&['s-if','s-elif','s-else','s-for'].includes(p.name))
  if(directives.length!==1||directives[0].name!=='s-if'||directives[0].value?.content.trim()!=='true')return edits
  const p=directives[0]
  edits.push({start:b.offset+p.loc.start.offset,end:b.offset+p.loc.end.offset,replacement:'',
    rule:'source_proven_redundant_true_root_condition_v1'})
  return edits
}
// Restore a source v-else after its same-owner/same-scope preceding v-if.
// A generated explicit complement (sometimes wrapped in {{ }}) must not hide
// the original branch chain from later source-bound render/property checks.
function complementElseEdits(expected,regions,require){
  const result=[],t=require('@babel/types'),babel=require('@babel/parser')
  const read=(text,target=false)=>{
    const raw=/^\s*{{([\s\S]+)}}\s*$/.exec(text??'')?.[1]??text
    let n=babel.parseExpression(expression(raw,require,target)),negated=false
    while(t.isUnaryExpression(n,{operator:'!'})){negated=!negated;n=n.argument}
    const path=n=>t.isIdentifier(n)&&!['__proto__','constructor','prototype'].includes(n.name)?n.name:
      t.isMemberExpression(n)&&!n.computed&&!n.optional&&t.isIdentifier(n.property)
        &&!['__proto__','constructor','prototype'].includes(n.property.name)&&path(n.object)?path(n.object)+'.'+n.property.name:null
    return {path:path(n),negated}
  }
  const live=n=>(n.children??[]).filter(c=>c.type!==3&&!(c.type===2&&!c.content.trim()))
  for(const [region,actual]of regions)for(const row of actual){
    const matches=expected.filter(r=>r.scope===region.scope&&r.path===row.path&&r.node.tag===row.node.tag)
    if(matches.length!==1)continue
    const original=matches[0],source=original.node,target=row.node,
      branches=sourceAttr(source,'else'),conditions=target.props.filter(p=>p.type===6&&['s-if','s-elif','s-else','s-for'].includes(p.name))
    if(branches.length!==1||branches[0].exp||branches[0].modifiers.length||sourceAttr(source,'for').length
      ||conditions.length!==1||conditions[0].name!=='s-if'||!conditions[0].value
      ||!ownsNative(original.region,source)||!ownsNative(region,target))continue
    const route=row.path.slice(0,row.path.lastIndexOf('/'))
    if(!route)continue
    const a=expected.filter(r=>r.scope===region.scope&&r.path===route),b=actual.filter(r=>r.path===route)
    if(a.length!==1||b.length!==1)continue
    const left=live(a[0].node),right=live(b[0].node),index=left.indexOf(source)
    if(index<1||left.length!==right.length||right[index]!==target||!left.every((n,i)=>n.type===1&&right[i].type===1&&n.tag===right[i].tag))continue
    const before=left[index-1],other=right[index-1],sourceIf=sourceAttr(before,'if'),targetIf=other.props.filter(p=>p.type===6&&p.name==='s-if')
    if(sourceIf.length!==1||sourceIf[0].modifiers.length||!sourceIf[0].exp||sourceAttr(before,'for').length
      ||sourceAttr(before,'else-if').length||targetIf.length!==1||!targetIf[0].value
      ||other.props.some(p=>p.type===6&&['s-for','s-elif','s-else'].includes(p.name))
      ||!ownsNative(original.region,before)||!ownsNative(region,other))continue
    try{
      let current=route,owned=true
      while(current){
        const x=expected.filter(r=>r.scope===region.scope&&r.path===current),y=actual.filter(r=>r.path===current)
        if(x.length!==1||y.length!==1||!ownsNative(x[0].region,x[0].node)||!ownsNative(region,y[0].node)
          ||structuralSignature(x[0].node,require,true)!==structuralSignature(y[0].node,require,false)
          ||x[0].node.props.some(p=>p.type===7&&(['html','text','pre','slot'].includes(p.name)||p.name==='bind'&&(!p.arg||!p.arg.isStatic)))){owned=false;break}
        current=current.slice(0,current.lastIndexOf('/'))
      }
      const s=read(sourceIf[0].exp.content),p=read(targetIf[0].value.content,true),q=read(conditions[0].value.content,true)
      if(!owned||!s.path||s.path!==p.path||s.negated!==p.negated||s.path!==q.path||s.negated===q.negated)continue
      const at=region.offset+conditions[0].loc.start.offset
      result.push({start:at,end:region.offset+conditions[0].loc.end.offset,replacement:'s-else',rule:'source_owned_complement_else_chain_v7'})
    }catch{/* Unknown expressions and ancestor scopes retain their diagnostics. */}
  }
  return result
}
// A model may close a repeated button before its source-owned action leaf.
// Restore only the unique adjacent leaf, preserving the loop/key, complete
// remaining text and declared event payload. Other attributes remain untouched
// and still have to satisfy the ordinary static/DOM/visual checks.
function loopActionLeafEdits(expected,regions,require){
  const result=[],t=require('@babel/types'),babel=require('@babel/parser')
  const live=n=>(n.children??[]).filter(c=>c.type!==3&&!(c.type===2&&!c.content.trim()))
  const text=(children,target)=>{
    const values=[]
    for(const c of children){
      if(c.type===3||c.type===2&&!c.content.trim()&&/[\r\n]/.test(c.content))continue
      if(c.type===2)values.push(['text',c.content])
      else if(c.type===5)values.push(['expression',expression(c.content.content,require,target)])
      else return null
    }
    return JSON.stringify(values)
  }
  function leaf(node,target,methods){
    if(node.children.some(c=>c.type!==2))return null
    const statics=[],events=[],seen=new Set()
    for(const p of node.props){
      if(!target&&p.type===7&&p.name==='on'&&p.arg?.isStatic&&p.arg.content==='click'&&p.exp){
        const modifiers=p.modifiers.map(m=>typeof m==='string'?m:m.content)
        if(modifiers.some(m=>!['stop','prevent'].includes(m)))return null
        events.push({expr:p.exp.content,modifiers});continue
      }
      if(target&&p.type===6&&p.name==='on-click'&&p.value){
        const match=/^((?:stop:|prevent:)*)([\s\S]+)$/.exec(p.value.content.trim())
        if(!match)return null
        const modifiers=match[1].split(':').filter(Boolean);if(new Set(modifiers).size!==modifiers.length)return null
        events.push({expr:match[2],modifiers});continue
      }
      if(p.type!==6||seen.has(p.name)||/^(on|s-|v-|@|:)/i.test(p.name)||['ref','is','slot'].includes(p.name)
        ||/[{}]/.test(p.value?.content??''))return null
      seen.add(p.name);statics.push([p.name,p.value?.content??null])
    }
    if(events.length!==1)return null
    const event=events[0],canonical=expression(event.expr,require,target,methods),call=babel.parseExpression(canonical)
    if(!t.isCallExpression(call)||call.optional||!t.isIdentifier(call.callee)||!methods.has(call.callee.name)
      ||call.arguments.some(a=>t.isSpreadElement(a)))return null
    return {text:node.children.map(c=>c.content).join(''),statics:JSON.stringify(statics.sort()),canonical,modifiers:event.modifiers}
  }
  for(const [region,actual]of regions)for(const row of actual){
    const sources=expected.filter(r=>r.scope===region.scope&&r.path===row.path&&r.node.tag===row.node.tag)
    if(sources.length!==1)continue
    const original=sources[0],sourceKids=live(original.node),targetKids=live(row.node)
    if(sourceKids.length!==1||targetKids.length!==2||sourceKids[0].type!==1||targetKids.some(n=>n.type!==1))continue
    const sourceLoop=sourceKids[0],targetLoop=targetKids[0],outside=targetKids[1],inside=(sourceLoop.children??[]).filter(n=>n.type===1)
    if(inside.length!==1||inside[0]!==live(sourceLoop).at(-1)||sourceLoop.tag!==targetLoop.tag
      ||inside[0].tag!==outside.tag||!sourceAttr(sourceLoop,'for').length
      ||[original.node,sourceLoop,inside[0]].some(n=>!ownsNative(original.region,n))
      ||[row.node,targetLoop,outside].some(n=>!ownsNative(region,n)))continue
    try{
      if(structuralSignature(sourceLoop,require,true)!==structuralSignature(targetLoop,require,false)
        ||text(sourceLoop.children.filter(n=>n!==inside[0]),false)!==text(targetLoop.children,true))continue
      let route=row.path,owned=true
      while(route){
        const a=expected.filter(r=>r.scope===region.scope&&r.path===route),b=actual.filter(r=>r.path===route)
        if(a.length!==1||b.length!==1||!ownsNative(a[0].region,a[0].node)||!ownsNative(region,b[0].node)
          ||structuralSignature(a[0].node,require,true)!==structuralSignature(b[0].node,require,false)
          ||a[0].node.props.some(p=>p.type===7&&(['html','text','pre','slot'].includes(p.name)||p.name==='bind'&&(!p.arg||!p.arg.isStatic)))){owned=false;break}
        route=route.slice(0,route.lastIndexOf('/'))
      }
      const aliases=new Set((sourceAttr(sourceLoop,'for')[0]?.exp?.content.match(/^\s*\(?\s*([\w$]+)(?:\s*,\s*([\w$]+))?\s*\)?\s+in\b/)??[]).slice(1).filter(Boolean)),
        methods=ownedTemplateMethods(original.region.owner,region.owner,aliases),a=leaf(inside[0],false,methods),b=leaf(outside,true,methods)
      if(!owned||!a||!b||a.text!==b.text||a.statics!==b.statics||a.canonical!==b.canonical
        ||b.modifiers.some(m=>!a.modifiers.includes(m)))continue
      const close='</'+targetLoop.tag+'>'
      if(!targetLoop.loc.source.endsWith(close))continue
      const insertion=region.offset+targetLoop.loc.end.offset-close.length
      result.push({start:region.offset+outside.loc.start.offset,end:region.offset+outside.loc.end.offset,replacement:'',rule:'source_owned_loop_action_leaf_reparent_v7'},
        {start:insertion,end:insertion,replacement:outside.loc.source,rule:'source_owned_loop_action_leaf_reparent_v7'})
    }catch{/* Ambiguous topology, scopes, callables or payloads are not moved. */}
  }
  return result
}
// HTML table section identity is observable: repeating tbody is not repeating
// tr. Move only an exact source loop/key and row-owned attributes across the
// otherwise empty section/row boundary. No subtree or business code is made up.
function tableRowLoopEdits(expected,regions,require){
  const result=[],live=n=>(n.children??[]).filter(c=>c.type!==3&&!(c.type===2&&!c.content.trim()))
  function attrs(node,target){
    const out=new Map()
    for(const p of node.props??[]){
      if(!target&&p.type===7&&(p.name==='for'||p.name==='bind'&&p.arg?.content==='key'))continue
      if(target&&p.type===6&&p.name==='s-for')continue
      let name,value
      if(!target&&p.type===7){
        if(p.name!=='bind'||!p.arg?.isStatic||!p.exp||p.modifiers.length)return null
        name=p.arg.content;value=['bound',name==='class'?classExpr(p,require):expression(p.exp.content,require)]
      }else if(p.type===6){
        name=p.name
        if(/^(s-|on-|v-|@|:)/i.test(name)||['ref','is','slot'].includes(name))return null
        const raw=p.value?.content??null,match=target&&/^\s*{{([\s\S]+)}}\s*$/.exec(raw??'')
        value=match?['bound',expression(match[1],require,true)]:['literal',raw]
        if(!match&&raw&&/[{}]/.test(raw))return null
      }else return null
      if(out.has(name))return null
      out.set(name,{p,value:JSON.stringify(value)})
    }
    return out
  }
  for(const [region,actual]of regions)for(const row of actual){
    if(!['tbody','thead','tfoot'].includes(row.node.tag))continue
    const sources=expected.filter(r=>r.scope===region.scope&&r.path===row.path&&r.node.tag===row.node.tag)
    if(sources.length!==1)continue
    const original=sources[0],left=live(original.node),right=live(row.node)
    if(left.length!==1||right.length!==1||left[0].tag!=='tr'||right[0].tag!=='tr'
      ||[original.node,left[0]].some(n=>!ownsNative(original.region,n))
      ||[row.node,right[0]].some(n=>!ownsNative(region,n)))continue
    try{
      const wanted=structuralSignature(left[0],require,true),actualLoop=structuralSignature(row.node,require,false)
      if(!wanted?.startsWith('for:')||wanted.includes('|')||wanted!==actualLoop
        ||structuralSignature(original.node,require,true)!==''||structuralSignature(right[0],require,false)!=='')continue
      const loops=rawAttr(row.node,'s-for');if(loops.length!==1)continue
      const sourceParent=attrs(original.node,false),sourceRow=attrs(left[0],false),
        targetParent=attrs(row.node,true),targetRow=attrs(right[0],true)
      if(!sourceParent||!sourceRow||!targetParent||!targetRow)continue
      let owned=true,route=row.path.slice(0,row.path.lastIndexOf('/'))
      while(route){
        const a=expected.filter(r=>r.scope===region.scope&&r.path===route),b=actual.filter(r=>r.path===route)
        if(a.length!==1||b.length!==1||!ownsNative(a[0].region,a[0].node)||!ownsNative(region,b[0].node)
          ||structuralSignature(a[0].node,require,true)!==structuralSignature(b[0].node,require,false)){
          owned=false;break
        }
        route=route.slice(0,route.lastIndexOf('/'))
      }
      if(!owned||[...targetRow].some(([k,v])=>sourceRow.get(k)?.value!==v.value))continue
      const transfer=[loops[0]]
      for(const [name,value]of sourceRow){
        if(targetRow.has(name))continue
        if(sourceParent.has(name)||targetParent.get(name)?.value!==value.value){owned=false;break}
        transfer.push(targetParent.get(name).p);targetParent.delete(name)
      }
      if(!owned||targetParent.size!==sourceParent.size
        ||[...targetParent].some(([k,v])=>sourceParent.get(k)?.value!==v.value))continue
      const open=/^<tr\b/i.exec(right[0].loc.source);if(!open)continue
      const insertion=region.offset+right[0].loc.start.offset+open[0].length
      result.push({start:insertion,end:insertion,replacement:' '+transfer.map(p=>p.loc.source).join(' '),
        rule:'source_owned_table_row_loop_carrier_v8'})
      for(const p of transfer)result.push({start:region.offset+p.loc.start.offset,end:region.offset+p.loc.end.offset,
        replacement:'',rule:'source_owned_table_row_loop_carrier_v8'})
    }catch{/* Unknown topology, attributes, expressions or scope stays blocked. */}
  }
  return result
}
function decodedAttributeEdits(source,code,require) {
  const expected = templateRegions(source,require,true).flatMap(region => nodes(region,require).map(n=>({...n,scope:region.scope,region}))), edits=[], noops=new Map()
  const actualRegions=new Map(templateRegions(code,require).map(region=>[region,nodes(region,require)]))
  const match = (region,path,node) => expected.filter(s => s.scope===region.scope && s.path===path && s.node.tag===node.tag)
  for (const [region,actual] of actualRegions) for (const {node,path} of actual) {
    const choices=match(region,path,node)
    if (choices.length !== 1) continue
    const src=choices[0].node, base=region.offset
    const add=(p,replacement,rule)=>edits.push({start:base+p.loc.start.offset,end:base+p.loc.end.offset,replacement,rule})
    const sourceOwned=ownsNative(choices[0].region,src)
    let matchingScope=true,loopScope=false,route=path
    const loopAliases=new Set()
    try{while(route){
      const a=expected.filter(r=>r.scope===region.scope&&r.path===route),b=actual.filter(r=>r.path===route)
      if(a.length!==1||b.length!==1||!ownsNative(a[0].region,a[0].node)||!ownsNative(region,b[0].node)
          ||a[0].node.tag!==b[0].node.tag){matchingScope=false;break}
      const left=structuralSignature(a[0].node,require,true),right=structuralSignature(b[0].node,require,false)
      if(sourceAttr(a[0].node,'for').length){
        loopScope=true
        const aliases=/^\s*\(?\s*([\w$]+)(?:\s*,\s*([\w$]+))?\s*\)?\s+in\b/.exec(sourceAttr(a[0].node,'for')[0].exp?.content??'')
        if(aliases)[aliases[1],aliases[2]].filter(Boolean).forEach(n=>loopAliases.add(n))
      }
      const opaque=a[0].node.props.some(p=>p.type===7&&(['html','text','pre','slot'].includes(p.name)
        ||p.name==='bind'&&(!p.arg||!p.arg.isStatic)))
      // A generated literal-true root guard introduces no lexical scope. Its
      // separate removal rule uses a strict parser and can only run AFTER a
      // malformed unquoted control attribute is repaired. Do not deadlock
      // those two source-proven repairs on each other's parser precondition.
      const redundantRoot=route.lastIndexOf('/')===0&&left===''&&right==='if:true'
      if(opaque||left===null||right===null||left!==right&&!redundantRoot){matchingScope=false;break}
      route=route.slice(0,route.lastIndexOf('/'))
    }}catch{matchingScope=false} // Unproven ancestor ownership/loop/condition.
    if(sourceOwned&&matchingScope&&ownsNative(region,node)&&!src.props.some(p=>p.type===7&&p.name==='bind'&&(!p.arg||!p.arg.isStatic))){
      // The HTML parser splits an unquoted San {= value =} into several
      // attributes. Recover its ORIGINAL byte span, never join parsed tokens
      // or invent a two-way binding. The exact operand must already be the
      // source's plain native v-model (not .number/.trim/custom/loop scope).
      // Numeric coercion and interaction equivalence remain separate checks.
      if(!loopScope&&['input','select','textarea'].includes(node.tag)){
        const models=sourceAttr(src,'model'),values=rawAttr(node,'value'),model=models[0]
        if(models.length===1&&!model.arg&&!model.modifiers.length&&values.length===1
            &&/^[A-Za-z_$][\w$]*$/.test(model.exp?.content.trim()??'')){
          const at=values[0].loc.start.offset
          const span=/^value\s*=\s*(\{=\s*([A-Za-z_$][\w$]*)\s*=\})(?=\s|\/?>)/.exec(region.text.slice(at))
          if(span&&span[2]===model.exp.content.trim())edits.push({start:base+at,end:base+at+span[0].length,
            replacement:'value="'+span[1]+'"',rule:'source_owned_native_two_way_binding_quotes_v17'})
        }
      }
      const htmlAttr=(n,name)=>n.props.filter(p=>p.type===6&&p.name.toLowerCase()===name)
      const htmlBind=(n,name)=>n.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content.toLowerCase()===name)
      if(node.tag==='select'&&!sourceAttr(src,'model').length&&!rawAttr(node,'value').length){
        const values=sourceAttr(src,'bind','value'),value=values[0]?.exp?.content.trim()
        const names=new Set(loopAliases),owner=choices[0].region.owner
        for(const prop of owner?.properties??[]){
          if(key(prop)==='props'){
            if(prop.value?.type==='ArrayExpression')prop.value.elements.forEach(p=>p?.type==='StringLiteral'&&names.add(p.value))
            else if(prop.value?.type==='ObjectExpression')prop.value.properties.forEach(p=>key(p)&&names.add(key(p)))
          }
          if(key(prop)==='data'&&prop.type==='ObjectMethod')for(const statement of prop.body.body)
            if(statement.type==='ReturnStatement'&&statement.argument?.type==='ObjectExpression')statement.argument.properties.forEach(p=>key(p)&&names.add(key(p)))
          if(key(prop)==='computed'&&prop.value?.type==='ObjectExpression')prop.value.properties.forEach(p=>key(p)&&names.add(key(p)))
        }
        if(values.length===1&&!values[0].modifiers.length&&/^[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*$/.test(value??'')
            &&names.has(value.split('.')[0])&&!value.split('.').some(p=>['constructor','prototype','__proto__','this'].includes(p))
            &&(!rawAttr(node,'VALUE').length||rawAttr(node,'VALUE').length===1&&rawAttr(node,'VALUE')[0].value?.content==='{{'+value+'}}')){
          const at=base+node.loc.start.offset+node.tag.length+1
          edits.push({start:at,end:at,replacement:' value="{{'+value+'}}"',rule:'source_owned_missing_native_select_value_v7'})
        }
      }
      const actualType=htmlAttr(node,'type'),sourceType=htmlAttr(src,'type'),boundType=htmlBind(src,'type')
      if(node.tag==='input'&&!sourceType.length&&!boundType.length&&actualType.length===1&&actualType[0].value?.content==='text')
        add(actualType[0],'','source_native_static_attribute_fidelity_v1')
      if(node.tag==='button'&&sourceType.length===1&&!boundType.length&&!actualType.length&&sourceType[0].value?.content==='button'){
        const at=base+node.loc.start.offset+node.tag.length+1
        edits.push({start:at,end:at,replacement:' type="button"',rule:'source_native_static_attribute_fidelity_v1'})
      }
      for(const p of node.props)if(p.type===6&&p.name.startsWith('aria-')&&!htmlAttr(src,p.name).length
          &&!htmlBind(src,p.name).length&&!p.value?.content.includes('{{'))
        add(p,'','source_native_static_attribute_fidelity_v1')
      if(node.tag==='option'){
        const wanted=sourceAttr(src,'bind','value'),value=rawAttr(node,'value')
        // An omitted source value derives from the same literal option text.
        // A generated equal value attribute is still an observable DOM change;
        // remove it only when source and target are the identical text leaf.
        if(!wanted.length&&!rawAttr(src,'value').length&&value.length===1&&value[0].value
            &&src.children.length===1&&node.children.length===1&&src.children[0].type===2&&node.children[0].type===2
            &&src.children[0].content===node.children[0].content&&src.children[0].content.trim()
            &&value[0].value.content===src.children[0].content.trim()
            &&!/[{}&<>]/.test(value[0].value.content))
          add(value[0],'','source_literal_option_absent_value_attribute_v7')
        if(wanted.length===1&&!wanted[0].modifiers.length&&value.length===1&&value[0].value)try{
          const ast=require('@babel/parser').parseExpression(wanted[0].exp.content),t=require('@babel/types')
          if((t.isNumericLiteral(ast)||t.isStringLiteral(ast))&&String(ast.value)===value[0].value.content&&!/[&<>]/.test(String(ast.value))){
            const exp=expression(wanted[0].exp.content,require),q=exp.includes('"')?"'":'"'
            if(!exp.includes(q))add(value[0],'value='+q+'{{'+exp+'}}'+q,'source_native_literal_option_binding_v1')
          }
        }catch{/* Do not evaluate unknown source constants. */}
      }
    }
    const classes=rawAttr(node,'class'), binding=sourceAttr(src,'bind','class')
    // Vue trims string-valued dynamic classes. Restore actual serialized class
    // bytes for one finite, pure root-state concatenation, not a DOM waiver.
    if(region.outer&&sourceOwned&&matchingScope&&ownsNative(region,node)&&classes.length===1&&binding.length===1
        &&!binding[0].modifiers.length&&!rawAttr(src,'class').length
        &&!src.props.some(p=>p.type===7&&p.name==='bind'&&(!p.arg||!p.arg.isStatic))
        &&!node.props.some(p=>p.type===6&&p.name.toLowerCase()==='classname'))try{
      const t=require('@babel/types'),generate=require('@babel/generator').default
      const sourceExpr=require('@babel/parser').parseExpression(binding[0].exp.content),right=sourceExpr.right
      if(t.isBinaryExpression(sourceExpr,{operator:'+'})&&t.isStringLiteral(sourceExpr.left)
          &&t.isConditionalExpression(right)&&t.isIdentifier(right.test)
          &&t.isStringLiteral(right.consequent)&&t.isStringLiteral(right.alternate)
          &&[sourceExpr.left.value,right.consequent.value,right.alternate.value].every(s=>/^[\w\- \t\r\n]*$/.test(s))
          &&nonNullableRootState(source,right.test.name,require)){
        // compiler-dom normalizes class attribute whitespace; use the exact
        // literal bytes here because those bytes are the defect being fixed.
        const literal=classes[0].value?.loc.source??'',raw=['"',"'"].includes(literal[0])?literal.slice(1,-1):''
        const whole=/^\s*{{([\s\S]+)}}\s*$/.exec(raw),parts=/^([^{}]*){{([\s\S]+)}}([^{}]*)$/.exec(raw)
        const exact=whole&&expression(whole[1],require)===expression(binding[0].exp.content,require)
          ||parts&&parts[1]===sourceExpr.left.value&&!parts[3]&&expression(parts[2],require)===expression(generate(right).code,require)
        const before=[sourceExpr.left.value+right.consequent.value,sourceExpr.left.value+right.alternate.value],after=before.map(s=>s.trim())
        if(exact&&before.some((s,i)=>s!==after[i])){
          const normalized=t.conditionalExpression(right.test,t.stringLiteral(after[0]),t.stringLiteral(after[1]))
          const exp=expression(generate(normalized).code,require),q=exp.includes('"')?"'":'"'
          if(!exp.includes(q))add(classes[0],'class='+q+'{{'+exp+'}}'+q
            +(after.some(s=>!s)?' className='+q+'{{'+exp+'}}'+q:''),'source_string_class_trim_v1')
        }
      }
    }catch{/* Unknown values, captures and class expressions stay strict. */}
    // San skips className='' when the property is already empty, leaving the
    // class attribute absent. The native className setter preserves Vue's
    // observable class="" without changing comparison/CSS observer policy.
    if(src.ns===0&&classes.length===1&&binding.length===1&&!binding[0].modifiers.length
        &&!rawAttr(src,'class').length&&!node.props.some(p=>p.type===6&&p.name.toLowerCase()==='classname'))try{
      const p=classes[0],m=/^\s*{{([\s\S]+)}}\s*$/.exec(p.value?.content??'')
      const exp=m&&require('@babel/parser').parseExpression(m[1]),t=require('@babel/types')
      if(exp&&t.isConditionalExpression(exp)&&t.isStringLiteral(exp.consequent)&&t.isStringLiteral(exp.alternate)
          &&expression(m[1],require)===classExpr(binding[0],require)){
        const q=p.value.loc.source[0],at=base+p.loc.end.offset
        if(['"',"'"].includes(q)&&!p.value.content.includes('&'))edits.push({start:at,end:at,
          replacement:' className='+q+p.value.content+q,rule:'source_string_class_native_attribute_reflection_v1'})
      }
    }catch{/* Unknown class values are not forced to strings. */}
    // A native defaultValue property reflects the *real* HTML value attribute.
    // Only source :value (not v-model) and proven non-null internal state; no
    // nullable props, file/checkbox/radio, unknown loops or duplicate bindings.
    if(region.outer&&node.tag==='input'&&!sourceAttr(src,'model').length
        &&!src.props.some(p=>p.type===7&&p.name==='bind'&&p.arg?.content==='type')
        &&!node.props.some(p=>p.type===6&&p.name.toLowerCase()==='defaultvalue'))try{
      const wanted=sourceAttr(src,'bind','value'),actual=rawAttr(node,'value'),type=rawAttr(src,'type')
      const field=wanted[0]?.exp?.content.trim(),value=nativeValueBinding(actual[0]?.value?.content)
      if(wanted.length===1&&!wanted[0].modifiers.length&&actual.length===1&&type.length<=1
          &&['text','number','range','search','email','url','tel','password','hidden'].includes(type[0]?.value?.content??'text')
          &&value?.field===field&&!value.twoWay&&nonNullableRootState(source,field,require)){
        const at=base+actual[0].loc.end.offset,q=actual[0].value.loc.source[0]
        if(['"',"'"].includes(q))edits.push({start:at,end:at,replacement:' defaultValue='+q+'{{'+field+'}}'+q,
          rule:'source_nonnullable_native_value_attribute_reflection_v1'})
      }
    }catch{/* No proof means no native attribute change. */}
    // Vue's native :value writes both the live property and HTML attribute.
    // San normally writes only the property. An uppercase HTML attribute has
    // no JS property handler, so San setAttribute reflects/removes it even for
    // null. Keep the existing value/two-way/event binding unchanged. Restrict
    // to matched simple state expressions and calibrated text-like controls;
    // select initial selection, checkbox/radio/file and v-model are separate.
    if(region.outer&&src.ns===0&&['input','textarea'].includes(node.tag)
        &&!sourceAttr(src,'model').length&&!src.props.some(p=>p.type===7&&p.name==='bind'&&(!p.arg||p.arg.content==='type'))
        &&!node.props.some(p=>p.type===6&&(p.name.toLowerCase()==='defaultvalue'||p.name.toLowerCase()==='value'&&p.name!=='value'))
        &&!edits.some(e=>e.rule==='source_nonnullable_native_value_attribute_reflection_v1'&&e.start>=base+node.loc.start.offset&&e.start<=base+node.loc.end.offset))try{
      const wanted=sourceAttr(src,'bind','value'),actual=rawAttr(node,'value'),type=rawAttr(src,'type'),targetType=rawAttr(node,'type')
      const field=wanted[0]?.exp?.content.trim(),v=nativeValueBinding(actual[0]?.value?.content)
      if(wanted.length===1&&!wanted[0].modifiers.length&&actual.length===1&&/^[A-Za-z_$][\w$]*$/.test(field??'')
          &&v?.field===field&&type.length<=1&&targetType.length===type.length
          &&(type[0]?.value?.content??'text')===(targetType[0]?.value?.content??'text')
          &&(node.tag==='textarea'||['text','number','range','search','email','url','tel','password','hidden'].includes(type[0]?.value?.content??'text'))){
        const q=actual[0].value.loc.source[0],at=base+actual[0].loc.end.offset
        if(['"',"'"].includes(q))edits.push({start:at,end:at,replacement:' VALUE='+q+'{{'+field+'}}'+q,
          rule:'source_native_nullable_value_attribute_reflection_v2'})
      }
    }catch{/* An unknown binding does not justify changing a native control. */}
    if (classes.length===2 && binding.length===1) try {
      const fixed=classes.filter(p=>p.value && !p.value.content.includes('{{')), dynamic=classes.filter(p=>/^\s*{{([\s\S]+)}}\s*$/.test(p.value?.content??''))
      if (fixed.length===1 && dynamic.length===1 && rawAttr(src,'class').length===1 &&
          rawAttr(src,'class')[0].value?.content===fixed[0].value.content && !/[&\\]/.test(fixed[0].value.content) &&
          expression(dynamic[0].value.content.trim().slice(2,-2),require,true)===classExpr(binding[0],require)) {
        const value=dynamic[0].value.loc.source, q=value[0]
        if (['"',"'"].includes(q) && !fixed[0].value.content.includes(q)) {
          add(fixed[0],'','source_proven_duplicate_class_merge_v1')
          add(dynamic[0],'class='+q+fixed[0].value.content+' '+value.slice(1,-1)+q,'source_proven_duplicate_class_merge_v1')
        }
      }
    } catch { /* Unknown class maps stay blocked. */ }
    const methodNames=sourceOwned&&matchingScope&&ownsNative(region,node)?
      ownedTemplateMethods(choices[0].region.owner,region.owner,loopAliases):new Set()
    for (const p of node.props) {
      if (p.type!==6) continue
      if(!p.value){
        // A bare on-dragover.prevent is an HTML boolean attribute, not a San
        // handler. Recover only an exact modifier-only source event; never
        // invent a missing source handler, keyboard filter or .self guard.
        if(sourceOwned&&matchingScope&&ownsNative(region,node)&&region.owner&&p.name.startsWith('on-')){
          const parts=p.name.slice(3).split('.'),events=sourceAttr(src,'on',parts[0])
          const modifiers=events[0]?.modifiers.map(m=>typeof m==='string'?m:m.content)??[]
          if(events.length===1&&!events[0].exp?.content.trim()&&modifiers.length
              &&modifiers.every(m=>['stop','prevent'].includes(m))&&rawAttr(node,p.name).length===1){
            const identity=region.scriptOffset+region.owner.start
            let plan=noops.get(identity)
            if(!plan){let name='__migrationNoopEvent',i=0;while(code.includes(name))name='__migrationNoopEvent'+(++i)
              plan={region,name};noops.set(identity,plan)}
            add(p,'on-'+parts[0]+'="'+modifiers.map(m=>m+':').join('')+plan.name+'($event)"',
              'source_owned_bare_modifier_event_v18')
          }
        }
        continue
      }
      const v=p.value.content, q=p.value.loc.source[0]
      if (!['"',"'"].includes(q) || p.value.loc.source.slice(1,-1)!==v) continue
      if (!p.name.startsWith('on-') && p.name!=='s-for') try {
        const wrapped=/^\s*{{([\s\S]+)}}\s*$/.exec(v)
        const directive=['s-if','s-elif'].includes(p.name), bindings=directive?
          sourceAttr(src,p.name==='s-if'?'if':'else-if'):sourceAttr(src,'bind',p.name)
        const operand=wrapped?.[1]??(directive?v:null)
        if (bindings.length===1 && operand!==null && (directive || v.includes('this.data') || methodNames.size&&v.includes('this.'))
            && expression(operand,require,true,methodNames)===expression(bindings[0].exp.content,require)) {
          const exp=bindings[0].exp.content.trim(), next=directive?exp:'{{'+exp+'}}'
          if (!next.includes(q) && next!==v) {
            const replacement=p.name+'='+q+next+q
            require('san').parseTemplate('<div '+replacement+'></div>')
            add(p,replacement,expression(operand,require,true)!==expression(operand,require,true,methodNames)?
              'source_owned_template_method_receiver_v18':'source_matched_template_data_path_v1')
          }
        }
      } catch {}
      if (p.name==='s-for') try {
        const loops=sourceAttr(src,'for'), m=/^\s*\(?\s*([\w$]+)(?:\s*,\s*([\w$]+))?\s*\)?\s+in\s+([\s\S]+?)(?:\s+trackby\s+([\s\S]+))?\s*$/.exec(v)
        if (loops.length!==1 || !m) continue
        const s=/^\s*\(?\s*([\w$]+)(?:\s*,\s*([\w$]+))?\s*\)?\s+in\s+([\s\S]+)$/.exec(loops[0].exp?.content??''), keys=sourceAttr(src,'bind','key')
        const subtree=region.text.slice(node.loc.start.offset,node.loc.end.offset)
        const extraIndexUnused=s&&!s[2]&&m[2]&&!new RegExp('(^|[^\\w$])'+m[2].replace(/[$]/g,'\\$')+'(?=$|[^\\w$])')
          .test(subtree.slice(0,p.loc.start.offset-node.loc.start.offset)+subtree.slice(p.loc.end.offset-node.loc.start.offset))
        if (!s || m[1]!==s[1] || m[2]!==s[2]&&!extraIndexUnused || expression(m[3],require,true)!==expression(s[3],require) ||
            m[4] && (keys.length!==1 || expression(m[4],require,true)!==expression(keys[0].exp.content,require))) continue
        const collection=s[3].trim(), aliases=[s[1],s[2]].filter(Boolean).join(', ')
        // Restrict collections to San data paths; do not infer JS calls/filters.
        if (!/^[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*$/.test(collection)) continue
        let keyed=m[4]?.trim(),external=null
        if(!keyed&&keys.length===1){
          const markers=rawAttr(node,'trackby'),at=node.props.indexOf(markers[0]),operand=node.props[at+1]
          const wanted=keys[0].exp?.content.trim()
          if(markers.length===1&&!markers[0].value&&operand?.type===6&&!operand.value
              &&/^[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*$/.test(wanted??'')
              &&expression(operand.name,require)===expression(wanted,require)
              &&!rawAttr(src,'trackby').length&&!sourceAttr(src,'bind','trackby').length
              &&!rawAttr(src,operand.name).length&&!sourceAttr(src,'bind',operand.name).length
              &&/^\s+$/.test(region.text.slice(markers[0].loc.end.offset,operand.loc.start.offset))){
            keyed=wanted;external=[markers[0],operand]
          }
          const redundant=rawAttr(node,'key'),value=redundant[0]?.value?.content??''
          const bound=/^\s*(?:{{([\s\S]+)}}|{=([\s\S]+)=})\s*$/.exec(value)
          if(!keyed&&redundant.length===1&&bound&&!keys[0].modifiers.length
              &&!rawAttr(src,'key').length&&!markers.length
              &&/^[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*$/.test(wanted??'')
              &&expression(bound[1]??bound[2],require,true)===expression(wanted,require)){
            keyed=wanted;external=[redundant[0]]
          }
        }
        const next=aliases+' in '+collection+(keyed?' trackby '+keyed:'')
        // A redundant HTML key is observable DOM, not a San loop identity.
        // Remove only the exact source key already retained in this s-for.
        // Conflicting key values/duplicates remain visible diagnostics.
        if(keyed&&!external&&keys.length===1&&!keys[0].modifiers.length){
          const redundant=rawAttr(node,'key')
          const marker=/^\s*(?:{{([\s\S]+)}}|{=([\s\S]+)=})\s*$/.exec(redundant[0]?.value?.content??'')
          if(redundant.length===1&&marker&&!rawAttr(src,'key').length
              &&expression(marker[1]??marker[2],require,true)===expression(keyed,require)
              &&expression(keyed,require)===expression(keys[0].exp.content,require))
            add(redundant[0],'','source_matched_redundant_loop_key_v7')
        }
        if(external){
          if(next.includes(q))continue
          add(p,'s-for='+q+next+q,'source_matched_external_trackby_into_for_v1')
          for(const attr of external)add(attr,'','source_matched_external_trackby_into_for_v1')
          continue
        }
        if (next!==v) add(p,'s-for='+q+next+q,'source_matched_san_loop_alias_and_collection_v1')
      } catch {}
      if (p.name.startsWith('on-') && region.owner) {
        const parts=p.name.slice(3).split('.')
        let sourceEvents=sourceAttr(src,'on',parts[0])
        if (!sourceEvents.length && require('@vue/shared').isHTMLTag(node.tag) &&
            ['dragstart','dragend','dragover','dragenter','dragleave','drop'].includes(parts[0].replaceAll('-',''))) {
          parts[0]=parts[0].replaceAll('-','');sourceEvents=sourceAttr(src,'on',parts[0])
        }
        if (sourceEvents.length!==1) continue
        const modifiers=sourceEvents[0].modifiers.map(m=>typeof m==='string'?m:m.content)
        const srcExpr=sourceEvents[0].exp?.content?.trim()
        if (v.trim()) {
          // Vue's template $emit and San's instance fire share this bounded
          // single-payload form. Compare every operand against the actual
          // source before lowering script-only Data.get reads in a template.
          // Never rename arbitrary callees, guess payloads, or emulate .self
          // / keyboard filters with San event-name prefixes.
          if(sourceOwned&&matchingScope&&ownsNative(region,node)&&srcExpr
              &&modifiers.every(m=>['stop','prevent'].includes(m))){
            try{
              const babel=require('@babel/parser'),t=require('@babel/types')
              const left=babel.parseExpression(expression(srcExpr,require)),right=babel.parseExpression(expression(v,require,true))
              const shadow=(owner,name,vue=false)=>owner?.properties.some(p=>key(p)===name
                ||vue&&['methods','props'].includes(key(p))&&p.value?.properties?.some(v=>key(v)===name))
              const operand=n=>t.isIdentifier(n)||t.isStringLiteral(n)||t.isNumericLiteral(n)
                ||t.isBooleanLiteral(n)||t.isNullLiteral(n)||t.isMemberExpression(n)&&!n.optional
                  &&operand(n.object)&&(n.computed?t.isStringLiteral(n.property)||t.isNumericLiteral(n.property):t.isIdentifier(n.property))
              if(t.isCallExpression(left)&&!left.optional&&t.isIdentifier(left.callee,{name:'$emit'})
                  &&left.arguments.length===2&&t.isStringLiteral(left.arguments[0])&&left.arguments.every(operand)
                  &&t.isCallExpression(right)&&!right.optional&&t.isIdentifier(right.callee,{name:'fire'})
                  &&right.arguments.length===2&&right.arguments.every(operand)
                  &&!shadow(choices[0].region.owner,'$emit',true)&&!shadow(region.owner,'fire')){
                left.callee=t.identifier('fire')
                const wanted=expression(require('@babel/generator').default(left,{compact:true,comments:false}).code,require)
                if(wanted===expression(v,require,true)){
                  const next=modifiers.map(m=>m+':').join('')+wanted
                  require('san').parseTemplate('<div on-'+parts[0]+'='+q+next+q+'></div>')
                  if(!next.includes(q)&&(p.name!=='on-'+parts[0]||next!==v)){
                    add(p,'on-'+parts[0]+'='+q+next+q,'source_owned_emit_template_operands_v17')
                    continue
                  }
                }
              }
            }catch{/* Unsupported source/target grammar remains a diagnostic. */}
          }
          // Ordinary method/call grammar only. Assignments, .self and event
          // payload adapters belong to the existing bounded semantic repair.
          if (!srcExpr || modifiers.some(m=>!['stop','prevent','enter'].includes(m)) ||
              modifiers.includes('enter') && !['keyup','keydown','keypress'].includes(parts[0])) continue
          try {
            const canonical=expression(v,require,true), e=require('@babel/parser').parseExpression(srcExpr)
            if (canonical!==expression(srcExpr,require) || !['Identifier','CallExpression'].includes(e.type) ||
                !/^[A-Za-z_$][\w$]*(?:\([\s\S]*\))?$/.test(srcExpr)) continue
            const next=modifiers.map(m=>m+':').join('')+srcExpr
            if (!next.includes(q) && (p.name!=='on-'+parts[0] || next!==v))
              add(p,'on-'+parts[0]+'='+q+next+q,'source_proven_event_modifier_and_operand_v1')
          } catch {}
          continue
        }
        if (srcExpr || !modifiers.length || modifiers.some(m=>!['stop','prevent'].includes(m))) continue
        const identity=region.scriptOffset+region.owner.start
        let plan=noops.get(identity)
        if (!plan) {
          let name='__migrationNoopEvent', i=0
          while (code.includes(name)) name='__migrationNoopEvent'+(++i)
          plan={region,name}; noops.set(identity,plan)
        }
        add(p,'on-'+parts[0]+'='+q+modifiers.map(m=>m+':').join('')+plan.name+'($event)'+q,'source_proven_empty_modifier_event_v1')
      }
    }
    const sText=(src.children??[]).filter(n=>n.type===5), nText=(node.children??[]).filter(n=>n.type===5)
    if (sText.length===nText.length) for(let i=0;i<sText.length;i++) try {
      const wanted=sText[i].content.content, actual=nText[i].content.content
      if ((actual.includes('this.data') || methodNames.size&&actual.includes('this.')) && wanted!==actual
          && expression(actual,require,true,methodNames)===expression(wanted,require)) {
        const replacement='{{'+wanted+'}}'
        require('san').parseTemplate('<div>'+replacement+'</div>')
        edits.push({start:base+nText[i].loc.start.offset,end:base+nText[i].loc.end.offset,replacement,
          rule:expression(actual,require,true)!==expression(actual,require,true,methodNames)?
            'source_owned_template_method_receiver_v18':'source_matched_template_data_path_v1'})
      }
    } catch {}
  }
  // A missing sibling may shift an SVG leaf's ordinal path. Recover only its
  // unique source loop declaration under the same unchanged ancestor scope.
  // This does not add/reparent missing nodes or certify the remaining DOM.
  for(const [region,actual] of actualRegions)for(const row of actual){
    const props=rawAttr(row.node,'s-for'),p=props[0],raw=p?.value?.content
    const tuple=/^\s*\(\s*([A-Za-z_$][\w$]*)(?:\s*,\s*([A-Za-z_$][\w$]*))?\s*\)\s+in\s+([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)(?:\s+trackby\s+([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*))?\s*$/.exec(raw??'')
    if(props.length!==1||!tuple||edits.some(e=>e.start===region.offset+p.loc.start.offset))continue
    const native=(r,n)=>ownsNative(r,n)||n.ns===1&&require('@vue/shared').isSVGTag(n.tag)&&r.owner
      &&!r.owner.properties.some(p=>!key(p)||['mixins','extends','setup'].includes(key(p)))
      &&r.owner.properties.filter(p=>key(p)==='components').every(p=>p.value?.type==='ObjectExpression'
        &&p.value.properties.every(p=>key(p)&&key(p).toLowerCase()!==n.tag.toLowerCase()))
    if(!native(region,row.node))continue
    let signature
    try{signature=structuralSignature(row.node,require,false)}catch{continue}
    const choices=expected.filter(s=>{
      if(s.scope!==region.scope||s.node.tag!==row.node.tag||s.node.ns!==row.node.ns||!native(s.region,s.node)
          ||s.path.slice(0,s.path.lastIndexOf('/'))!==row.path.slice(0,row.path.lastIndexOf('/'))
          ||sourceAttr(s.node,'for').length!==1)return false
      let node=s.node
      // A fixed string prefix/suffix on the loop INDEX is injective within
      // that loop, so its positional identity is the same as the index. Do
      // not use this for item keys, arbitrary functions or non-injective maps.
      if(tuple[2]&&tuple[4]===tuple[2])try{
        const keys=sourceAttr(node,'bind','key'),value=keys[0]?.exp?.content,t=require('@babel/types')
        const expr=value&&require('@babel/parser').parseExpression(value)
        if(keys.length===1&&!keys[0].modifiers.length&&t.isBinaryExpression(expr,{operator:'+'})
            &&(t.isStringLiteral(expr.left)&&t.isIdentifier(expr.right,{name:tuple[2]})
              ||t.isStringLiteral(expr.right)&&t.isIdentifier(expr.left,{name:tuple[2]})))
          node={...node,props:node.props.map(p=>p===keys[0]?{...p,exp:{...p.exp,content:tuple[2]}}:p)}
      }catch{return false}
      try{return structuralSignature(node,require,true)===signature}catch{return false}
    })
    if(choices.length!==1||actual.filter(r=>{
      try{return r.node.tag===row.node.tag&&structuralSignature(r.node,require,false)===signature}catch{return false}
    }).length!==1)continue
    let route=row.path.slice(0,row.path.lastIndexOf('/')),safe=true
    while(route){
      const a=expected.filter(r=>r.scope===region.scope&&r.path===route),b=actual.filter(r=>r.path===route)
      if(a.length!==1||b.length!==1||!native(a[0].region,a[0].node)||!native(region,b[0].node)
          ||a[0].node.props.some(p=>p.type===7&&(['slot','html','text','pre'].includes(p.name)||p.name==='bind'&&(!p.arg||!p.arg.isStatic)))){safe=false;break}
      try{if(structuralSignature(a[0].node,require,true)!==structuralSignature(b[0].node,require,false)){safe=false;break}}catch{safe=false;break}
      route=route.slice(0,route.lastIndexOf('/'))
    }
    if(!safe)continue
    const next=[tuple[1],tuple[2]].filter(Boolean).join(', ')+' in '+tuple[3]+(tuple[4]?' trackby '+tuple[4]:'')
    const q=p.value.loc.source[0]
    if(!['"',"'"].includes(q)||next.includes(q))continue
    const replacement='s-for='+q+next+q
    try{require('san').parseTemplate('<svg><'+row.node.tag+' '+replacement+'/></svg>')}catch{continue}
    edits.push({start:region.offset+p.loc.start.offset,end:region.offset+p.loc.end.offset,replacement,rule:'source_unique_sibling_shifted_tuple_loop_v7'})
  }
  for (const {region,name} of noops.values()) {
    const at=region.scriptOffset+region.owner.start+1
    edits.push({start:at,end:at,replacement:'\n'+name+'() {},\n',rule:'source_proven_empty_modifier_event_v1'})
  }
  edits.push(...textSpanEdits(source,code,require))
  edits.push(...complementElseEdits(expected,actualRegions,require))
  edits.push(...loopActionLeafEdits(expected,actualRegions,require))
  edits.push(...tableRowLoopEdits(expected,actualRegions,require))
  edits.push(...(nativeSelectPlan(source,code,require)?.edits??[]))
  edits.push(...componentLiteralEdits(source,code,require))
  edits.push(...trueRootConditionEdits(source,code,require))
  return edits
}

// A generated duplicate event group may have been lifted from separate native
// descendants to their ancestor. Move it only when every source destination,
// owner, handler and complete lexical/conditional route is uniquely matched.
export function sourceMisplacedEventEdits(source,code,require){
  const sources=templateRegions(source,require,true),targets=templateRegions(code,require),plans=[]
  for(const target of targets){
    const source=sources.filter(x=>x.scope===target.scope)
    if(source.length!==1)continue
    const src=source[0],a=nodes(src,require),b=nodes(target,require)
    // Event dispatch accepts async functions too; do not confuse the stricter
    // synchronous render-helper proof with callability of native listeners.
    // Only eligibility metadata is projected. Function bodies/flags stay intact.
    const sourceMethods=src.owner?.properties.find(p=>key(p)==='methods')?.value
    const handlerNames=new Set(sourceMethods?.properties?.map(key)??[])
    const eventCallable=p=>p.type==='ObjectMethod'?{...p,async:false}:
      p.type==='ObjectProperty'&&p.value?.type==='FunctionExpression'?{...p,value:{...p.value,async:false}}:p
    const eventSource=src.owner&&{...src.owner,properties:src.owner.properties.map(p=>key(p)==='methods'&&p.value?.type==='ObjectExpression'
      ?{...p,value:{...p.value,properties:p.value.properties.map(eventCallable)}}:p)}
    const eventTarget=target.owner&&{...target.owner,properties:target.owner.properties.map(p=>handlerNames.has(key(p))?eventCallable(p):p)}
    const methods=ownedTemplateMethods(eventSource,eventTarget,new Set())
    const routeSafe=path=>{
      while(path){
        const s=a.filter(x=>x.path===path),d=b.filter(x=>x.path===path)
        if(s.length!==1||d.length!==1||!ownsNative(src,s[0].node)||!ownsNative(target,d[0].node))return false
        // Rebinding a listener through an opaque directive/loop is not proven.
        if(s[0].node.props.some(p=>p.type===7&&(['for','slot','html','text','pre'].includes(p.name)
            ||['on','bind'].includes(p.name)&&(!p.arg||!p.arg.isStatic))))return false
        try{const left=structuralSignature(s[0].node,require,true),right=structuralSignature(d[0].node,require,false)
          if(left===null||left!==right)return false}catch{return false}
        path=path.slice(0,path.lastIndexOf('/'))
      }return true
    }
    for(const row of b){
      const root=a.find(x=>x.path===row.path)?.node
      if(!root||!routeSafe(row.path))continue
      const events=new Set(row.node.props.filter(p=>p.type===6&&p.name.startsWith('on-')).map(p=>p.name))
      for(const event of events){
        const attrs=rawAttr(row.node,event),name=event.slice(3),pending=[],destinations=new Set()
        if(attrs.length<2||root.props.some(p=>p.type===7&&p.name==='on'&&(!p.arg||p.arg.content===name)))continue
        let valid=true
        for(const attr of attrs){
          const handler=attr.value?.content
          if(!/^[A-Za-z_$][\w$]*$/.test(handler??'')||!methods.has(handler)){valid=false;break}
          const expected=a.filter(x=>x.path.startsWith(row.path+'/')&&sourceAttr(x.node,'on',name).some(p=>
            p.arg?.isStatic&&!p.modifiers.length&&p.exp?.content.trim()===handler))
          if(expected.length!==1||destinations.has(expected[0].path)||!routeSafe(expected[0].path)){valid=false;break}
          const dst=b.filter(x=>x.path===expected[0].path)
          if(dst.length!==1||dst[0].node.props.some(p=>p.type===6&&p.name===event)){valid=false;break}
          destinations.add(expected[0].path)
          const at=target.offset+dst[0].node.loc.start.offset+1+dst[0].node.tag.length
          const rule='source_owned_misplaced_event_group_v7'
          pending.push({start:target.offset+attr.loc.start.offset,end:target.offset+attr.loc.end.offset,replacement:'',rule},
            {start:at,end:at,replacement:' '+attr.loc.source,rule})
        }
        if(valid)plans.push(...pending)
      }
    }
  }
  return mapRegionPlans(plans,targets)
}

// Repair one lost HTML event delimiter, not a changed handler/payload. A full
// parsed candidate, source-native route and a declared target function witness
// are required. Business method bytes and source/target semantic diagnostics
// remain untouched; successful parsing is never a migration-quality verdict.
export function sourceEventClosingQuoteEdits(source,code,require){
  const sources=templateRegions(source,require,true),targets=templateRegions(code,require),plans=[]
  const parser=require('@babel/parser'),t=require('@babel/types'),dom=require('@vue/compiler-dom')
  const fn=p=>p?.type==='ObjectMethod'&&p.kind==='method'?p:p?.type==='ObjectProperty'&&p.value?.type==='FunctionExpression'?p.value:null
  const arg=n=>t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
    ||t.isIdentifier(n,{name:'$event'})||t.isMemberExpression(n)&&!n.computed&&arg(n.object)&&t.isIdentifier(n.property)
  for(const target of targets){
    const matching=sources.filter(r=>r.scope===target.scope)
    if(matching.length!==1)continue
    const src=matching[0],expected=nodes(src,require),text=target.text,options=target.owner?.properties??[]
    const methods=options.find(p=>key(p)==='methods')?.value?.properties??[],candidates=[]
    for(const m of text.matchAll(/\bon-([A-Za-z][\w-]*)\s*=\s*(["'])/g)){
      const start=m.index+m[0].length,closing=text.indexOf(m[2],start)
      if(closing<0)continue
      for(const end of text.slice(start,closing).matchAll(/>\s*</g)){
        const at=start+end.index,value=text.slice(start,at).trim()
        let call
        try{call=parser.parseExpression(value)}catch{continue}
        if(!t.isCallExpression(call)||call.optional||!t.isIdentifier(call.callee)||!call.arguments.every(arg)
            ||['data','watch','ref','slot','constructor','__proto__'].includes(call.callee.name))continue
        const functions=[...options,...methods].filter(p=>key(p)===call.callee.name).map(fn)
        if(functions.length!==1||!functions[0]||functions[0].generator||call.arguments.length>functions[0].params.length)continue
        const candidate=text.slice(0,at)+m[2]+text.slice(at)
        try{dom.parse(candidate);require('san').parseTemplate(candidate)}catch{continue}
        const actual=nodes({...target,text:candidate},require),row=actual.find(r=>r.node.props.some(p=>p.type===6&&p.name==='on-'+m[1]&&p.loc.start.offset===m.index))
        const sourceRow=row&&expected.find(r=>r.path===row.path&&r.node.tag===row.node.tag)
        if(!sourceRow||!ownsNative(src,sourceRow.node)||!ownsNative(target,row.node))continue
        const events=sourceAttr(sourceRow.node,'on',m[1])
        if(events.length!==1||events[0].modifiers.length||!events[0].exp?.content.trim())continue
        let route=row.path,safe=true
        while(route){
          const a=expected.find(r=>r.path===route),b=actual.find(r=>r.path===route)
          if(!a||!b||!ownsNative(src,a.node)||!ownsNative(target,b.node)
              ||a.node.props.some(p=>p.type===7&&(['slot','html','text','pre'].includes(p.name)||['bind','on'].includes(p.name)&&(!p.arg||!p.arg.isStatic)))){safe=false;break}
          try{const left=structuralSignature(a.node,require,true),right=structuralSignature(b.node,require,false)
            if(left===null||left!==right){safe=false;break}}catch{safe=false;break}
          route=route.slice(0,route.lastIndexOf('/'))
        }
        if(safe)candidates.push({start:target.offset+at,end:target.offset+at,replacement:m[2],rule:'source_owned_event_attribute_closing_quote_v7'})
      }
    }
    if(candidates.length===1)plans.push(candidates[0])
  }
  return mapRegionPlans(plans,targets)
}

export function attributeEdits(source,code,require){
  return mapRegionPlans(decodedAttributeEdits(source,code,require),templateRegions(code,require))
}

// A separate byte-relative phase avoids overlaps with older identifier-only
// reflection rules. It uses the same cooked-literal offset mapper as all other
// template edits; business script bytes are never rewritten here.
export function nativeFidelityEdits(source,code,require){
  const sources=templateRegions(source,require,true),targets=templateRegions(code,require),edits=[]
  const nativeContext=nativeGraphContext(source,code,require)
  for(const region of targets){
    const matches=sources.filter(r=>r.scope===region.scope);if(matches.length!==1)continue
    const expected=nodes(matches[0],require),actual=nodes(region,require)
    const a=new Map(expected.map(r=>[r.path,r.node])),b=new Map(actual.map(r=>[r.path,r.node]))
    for(const row of actual){
      const src=a.get(row.path);if(!src||src.tag!==row.node.tag)continue
      let route=row.path,owned=true;const aliases=new Set()
      try{while(route){
        const x=a.get(route),y=b.get(route)
        if(!x||!y||x.tag!==y.tag||!ownsNative(matches[0],x)||!ownsNative(region,y)
            ||x.props.some(p=>p.type===7&&(['html','text','pre','slot'].includes(p.name)||p.name==='bind'&&(!p.arg||!p.arg.isStatic)))){owned=false;break}
        const left=structuralSignature(x,require,true),right=structuralSignature(y,require,false)
        if(left===null||right===null||left!==right){owned=false;break}
        const loop=sourceAttr(x,'for')[0]?.exp?.content
        if(loop){const m=/^\s*\(?\s*([\w$]+)(?:\s*,\s*([\w$]+))?\s*\)?\s+in\b/.exec(loop)
          if(!m){owned=false;break}m.slice(1).filter(Boolean).forEach(n=>aliases.add(n))}
        route=route.slice(0,route.lastIndexOf('/'))
      }}catch{owned=false}
      if(!owned)continue
      for(const e of nativePropertyEdits(src,row.node,matches[0].owner,aliases,require,
          (text,target=false)=>expression(text,require,target),region.owner,nativeContext))edits.push({...e,start:region.offset+e.start,end:region.offset+e.end})
    }
  }
  return mapRegionPlans(edits,targets)
}

// The source puts a loop on its sole native child, while the generated target
// puts the exact loop/key on the static wrapper. Restore only that ownership;
// preserve controls, events and target body bytes. No synthetic loop elements.
export function sourceLoopChildEdits(source,code,require){
  const sources=templateRegions(source,require,true),targets=templateRegions(code,require),edits=[]
  const children=n=>(n.children??[]).filter(c=>c.type!==3&&(c.type!==2||c.content.trim()))
  for(const region of targets){
    const matches=sources.filter(r=>r.scope===region.scope);if(matches.length!==1)continue
    const expected=nodes(matches[0],require),actual=nodes(region,require),a=new Map(expected.map(r=>[r.path,r.node])),b=new Map(actual.map(r=>[r.path,r.node]))
    for(const row of actual)try{
      const x=a.get(row.path),y=row.node,xc=x&&children(x),yc=children(y)
      if(!x||x.tag!==y.tag||xc.length!==1||yc.length!==1||xc[0].type!==1||yc[0].type!==1||xc[0].tag!==yc[0].tag)continue
      if(![x,xc[0]].every(n=>ownsNative(matches[0],n))||![y,yc[0]].every(n=>ownsNative(region,n)))continue
      const loop=rawAttr(y,'s-for'),wanted=sourceAttr(xc[0],'for'),key=sourceAttr(xc[0],'bind','key')
      if(loop.length!==1||!loop[0].value||wanted.length!==1||key.length!==1||!key[0].arg?.isStatic||wanted[0].modifiers.length||key[0].modifiers.length
          ||sourceAttr(x,'for').length||rawAttr(yc[0],'s-for').length)continue
      const signature=structuralSignature({...yc[0],props:[...yc[0].props,loop[0]]},require,false)
      if(signature===null||signature!==structuralSignature(xc[0],require,true)||!signature.startsWith('for:')||signature.includes('|'))continue
      if(x.props.some(p=>p.type!==6)||y.props.some(p=>p.type!==6||p.name!=='s-for'&&(/^(on-|s-)/.test(p.name)||/[{]/.test(p.value?.content??''))))continue
      const fixed=n=>n.props.filter(p=>p.type===6&&p.name!=='s-for').map(p=>[p.name,p.value?.content??null]).sort((u,v)=>u[0].localeCompare(v[0]))
      if(JSON.stringify(fixed(x))!==JSON.stringify(fixed(y)))continue
      let route=row.path.slice(0,row.path.lastIndexOf('/')),owned=true
      while(route){const u=a.get(route),v=b.get(route)
        if(!u||!v||u.tag!==v.tag||!ownsNative(matches[0],u)||!ownsNative(region,v)
            ||u.props.some(p=>p.type===7&&(['html','text','pre','slot'].includes(p.name)||p.name==='bind'&&(!p.arg||!p.arg.isStatic)))
            ||structuralSignature(u,require,true)!==''||structuralSignature(v,require,false)!==''){owned=false;break}
        route=route.slice(0,route.lastIndexOf('/'))
      }
      if(!owned)continue
      const topology=(n,r,vue)=>{
        if(!ownsNative(r,n)||n.props.some(p=>p.type===7&&(!vue||!['for','if','else-if','else','bind','on','model'].includes(p.name)
            ||p.name==='bind'&&(!p.arg||!p.arg.isStatic))))return null
        return [n.tag,...(n.children??[]).filter(c=>c.type===1).map(c=>topology(c,r,vue))]
      }
      const sourceTree=JSON.stringify(topology(xc[0],matches[0],true)),targetTree=JSON.stringify(topology(yc[0],region,false))
      if(sourceTree!==targetTree||sourceTree.includes('null'))continue
      const start=region.offset+loop[0].loc.start.offset,insertion=region.offset+yc[0].loc.start.offset+1+yc[0].tag.length
      edits.push({start,end:region.offset+loop[0].loc.end.offset,replacement:'',rule:'source_owned_loop_child_placement_v19'},
        {start:insertion,end:insertion,replacement:' '+loop[0].loc.source,rule:'source_owned_loop_child_placement_v19'})
    }catch{/* Malformed, ambiguous or mixed-content owners remain diagnostic. */}
  }
  return mapRegionPlans(edits,targets)
}

export function mapRegionPlans(plans,regions){
  return plans.flatMap(edit=>{
    const region=regions.find(r=>r.literalMap&&edit.start>=r.offset&&edit.end<=r.offset+r.text.length)
    if(!region)return [edit]
    const mapped=mapTemplateEdit(edit,region)
    return mapped?[mapped]:[]
  })
}


