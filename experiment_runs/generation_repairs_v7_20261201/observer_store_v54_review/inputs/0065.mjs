// Source-owned single-child key lowering. No multi-row identity promise.
export function singletonKeyPlan(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),parser=require('@babel/parser'),
    t=require('@babel/types'),traverse=require('@babel/traverse').default,generate=require('@babel/generator').default,
    {createHash}=require('crypto'),{isHTMLTag,isSVGTag}=require('@vue/shared'),
    {one,safe,sourceParent,registered,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const none={edits:[],proofs:[],production_admission:true},elements=n=>(n.children??[]).filter(c=>c.type===1)
  const print=n=>generate(clean(n),{compact:true,comments:false,jsescOption:{quotes:'single'}}).code
  const normalizedTag=s=>s.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()
  const shape=(a,b)=>a.tag===b.tag&&elements(a).length===elements(b).length&&elements(a).every((n,i)=>shape(n,elements(b)[i]))
  const attr=(n,name)=>{const ps=n.props.filter(p=>p.type===6&&p.name===name);return ps.length===1?ps[0]:null}
  const binding=(n,name)=>{const ps=n.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content===name&&!p.modifiers.length);return ps.length===1?ps[0]:null}
  const ordinary=k=>typeof k==='string'&&/^[A-Za-z_$][\w$]*$/.test(k)&&!['__proto__','constructor','prototype','data','watch','fire'].includes(k)
  try{
    const a=parse(source),b=parse(code),s=a.descriptor,d=b.descriptor
    if(a.errors.length||b.errors.length||!s.template||!d.template||!s.script||!d.script||s.scriptSetup||d.scriptSetup)return none
    const sa=parser.parse(s.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.script.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta)
    if(!safe(sr)||!safe(tr)||['mixins','extends','render','functional'].some(k=>one(sr,k)||one(tr,k)))return none
    const fields=new Set(),data=one(sr,'data'),props=one(sr,'props')?.value
    if(data){if(!t.isObjectMethod(data)||data.async||data.params.length||data.body.body.length!==1||!t.isReturnStatement(data.body.body[0])||!safe(data.body.body[0].argument))return none
      for(const p of data.body.body[0].argument.properties){if(!t.isObjectProperty(p)||p.computed||!ordinary(key(p)))return none;fields.add(key(p))}}
    if(props){if(t.isArrayExpression(props)&&props.elements.every(t.isStringLiteral))props.elements.forEach(p=>fields.add(p.value))
      else if(safe(props))props.properties.forEach(p=>fields.add(key(p)));else return none}
    let native=true,san
    traverse(ta,{Program(p){san=p.scope.getBinding('san');if(p.scope.getBinding('require')||p.scope.getBinding('module'))native=false},
      Scope(p){if(['WeakMap','Map','Number','String'].some(n=>p.scope.hasOwnBinding(n)))native=false},
      AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object;if(t.isIdentifier(n)&&['san','WeakMap','Map','Number','String'].includes(n.name))native=false}})
    if(!native||!san?.constant||!san.path.isVariableDeclarator()||san.path.parent.kind!=='const')return none
    const init=san.path.node.init
    if(!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})||init.arguments.length!==1||!t.isStringLiteral(init.arguments[0],{value:'san'}))return none
    let reflect=false;traverse(sa,{MemberExpression(p){if(t.isThisExpression(p.node.object)&&(!p.node.computed&&['$refs','$parent','$root','$options','$el'].includes(p.node.property.name)||p.node.computed))reflect=true}})
    if(reflect)return none
    const errors=[],u=dom.parse(s.template.content,{onError:e=>errors.push(e)}),v=dom.parse(d.template.content,{onError:e=>errors.push(e)})
    if(errors.length||!shape(u,v))return none
    const pure=n=>t.isIdentifier(n)&&fields.has(n.name)||t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
      ||t.isMemberExpression(n)&&!n.optional&&pure(n.object)&&(n.computed?t.isStringLiteral(n.property)&&ordinary(n.property.value):ordinary(n.property.name))
      ||t.isConditionalExpression(n)&&pure(n.test)&&pure(n.consequent)&&pure(n.alternate)
      ||t.isLogicalExpression(n)&&['&&','||'].includes(n.operator)&&pure(n.left)&&pure(n.right)
      ||t.isUnaryExpression(n)&&n.operator==='!'&&pure(n.argument)
    const scope=(n,vue)=>{
      const rows=[]
      for(const p of n.props??[]){
        if(p.type===7&&['for','slot'].includes(p.name)||p.type===6&&['s-for','s-ref','slot','slot-scope'].includes(p.name))return null
        const kind=p.type===7&&['if','else-if','else'].includes(p.name)?p.name:p.type===6&&['s-if','s-else-if','s-else'].includes(p.name)?p.name.slice(2):null
        if(kind){const value=vue?p.exp?.content:p.value?.content;rows.push([kind,kind==='else'?'':print(parser.parseExpression(value))])}
      }return JSON.stringify(rows)
    }
    const candidates=[]
    const targetKey=n=>{
      if(t.isCallExpression(n)&&!n.optional&&t.isMemberExpression(n.callee)&&!n.callee.computed&&t.isIdentifier(n.callee.property,{name:'get'})
        &&t.isMemberExpression(n.callee.object)&&!n.callee.object.computed&&t.isThisExpression(n.callee.object.object)
        &&t.isIdentifier(n.callee.object.property,{name:'data'})&&n.arguments.length===1&&t.isStringLiteral(n.arguments[0])){
        const parts=n.arguments[0].value.split('.')
        if(!parts.every(ordinary)||!fields.has(parts[0]))throw Error('unproved_key_data_path')
        return parts.slice(1).reduce((base,k)=>t.memberExpression(base,t.identifier(k)),t.identifier(parts[0]))
      }
      const result=t.cloneNode(n,true)
      for(const [k,value]of Object.entries(result))if(!['loc','extra','comments'].includes(k)){
        if(Array.isArray(value))result[k]=value.map(v=>v&&typeof v.type==='string'?targetKey(v):v)
        else if(value&&typeof value.type==='string')result[k]=targetKey(value)
      }return result
    }
    const visit=(x,y,path,valid=true)=>{
      const sx=scope(x,true),sy=scope(y,false);valid=valid&&sx!==null&&sx===sy
      if(valid&&x.type===1&&!isHTMLTag(x.tag)&&!isSVGTag(x.tag)&&x.tag!=='template'){
        const original=binding(x,'key'),target=attr(y,'key'),raw=target?.value?.content?.trim()
        if(original?.exp&&raw&&elements(x).length===0&&elements(y).length===0){
          const match=/^\{\{([\s\S]*)\}\}$/.exec(raw)||/^\{=([\s\S]*)=\}$/.exec(raw),expr=parser.parseExpression(original.exp.content)
          const xreg=registered(sa,sr,normalizedTag(x.tag),false),yreg=registered(ta,tr,normalizedTag(y.tag),true)
          if(match&&pure(expr)&&xreg&&yreg&&print(expr)===print(targetKey(parser.parseExpression(match[1].trim()))))candidates.push({node:y,target,expr,path})
        }
      }
      elements(x).forEach((n,i)=>visit(n,elements(y)[i],path+'/'+n.tag+'['+i+']',valid))
    }
    visit(u,v,'')
    if(candidates.length!==1)return none
    const row=candidates[0],suffix=createHash('sha256').update(source+'\n'+row.path).digest('hex').slice(0,12),prefix='__sourceKey_'+suffix
    if(source.includes(prefix)||code.includes(prefix))return none
    const names={objects:prefix+'_objects',symbols:prefix+'_symbols',counter:prefix+'_next',codec:prefix+'_token',slots:prefix+'_slots',item:prefix+'_item'}
    const codec=`const ${names.objects}=new WeakMap(),${names.symbols}=new Map();let ${names.counter}=0;
function ${names.codec}(value){if(value==null)return 'null';const type=typeof value;
if(type==='object'||type==='function'){if(!${names.objects}.has(value))${names.objects}.set(value,++${names.counter});return 'object:'+${names.objects}.get(value)}
if(type==='symbol'){if(!${names.symbols}.has(value))${names.symbols}.set(value,++${names.counter});return 'symbol:'+${names.symbols}.get(value)}
if(type==='number'&&Number.isNaN(value))throw Error('source_nan_key_render_epoch_unsupported');return type+':'+String(value)}\n`
    const lower=n=>{
      if(t.isIdentifier(n)){if(!fields.has(n.name))throw Error('unknown_key_field');return t.callExpression(t.memberExpression(t.memberExpression(t.thisExpression(),t.identifier('data')),t.identifier('get')),[t.stringLiteral(n.name)])}
      const result=t.cloneNode(n,true)
      if(t.isMemberExpression(n)){result.object=lower(n.object);return result}
      if(t.isConditionalExpression(n)){result.test=lower(n.test);result.consequent=lower(n.consequent);result.alternate=lower(n.alternate);return result}
      if(t.isLogicalExpression(n)){result.left=lower(n.left);result.right=lower(n.right);return result}
      if(t.isUnaryExpression(n)){result.argument=lower(n.argument);return result}
      return result
    }
    const getter=`${names.slots}(){return [{key:${names.codec}(${print(lower(row.expr))})}]}`
    const computed=one(tr,'computed'),edits=[{start:d.template.loc.start.offset+row.target.loc.start.offset,
      end:d.template.loc.start.offset+row.target.loc.end.offset,replacement:`s-for="${names.item} in ${names.slots} trackby ${names.item}.key"`,rule:'source_single_keyed_child_v40'},
      {start:d.script.loc.start.offset+(ta.program.directives.at(-1)?.end??0),end:d.script.loc.start.offset+(ta.program.directives.at(-1)?.end??0),
        replacement:(ta.program.directives.length?'\n':'')+codec,rule:'source_single_keyed_child_v40'}]
    if(computed){if(!safe(computed.value))return none;edits.push({start:d.script.loc.start.offset+computed.value.end-1,end:d.script.loc.start.offset+computed.value.end-1,
      replacement:(computed.value.properties.length?',':'')+getter,rule:'source_single_keyed_child_v40'})}
    else edits.push({start:d.script.loc.start.offset+tr.start+1,end:d.script.loc.start.offset+tr.start+1,replacement:`computed:{${getter}},`,rule:'source_single_keyed_child_v40'})
    return {edits,proofs:[{source_path:row.path,source_key_expression:print(row.expr),fields:[...fields],names,
      native_san_private_APIs_used:false,single_child_only:true,nan_key_epoch_supported:false}],production_admission:true}
  }catch{return none}
}


// Compiler-artifact proof. Never strip a merely similar helper.

export function prepareSingletonKeyArtifact(source,code,require){
  const none={code,edits:[],applied:false,ownership_proven:false,production_admission:true}
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),dom=require('@vue/compiler-dom'),
    t=require('@babel/types'),generate=require('@babel/generator').default,
    {one,safe,sourceParent,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const print=n=>generate(clean(n),{compact:true,comments:false,jsescOption:{quotes:'single'}}).code
  const elements=n=>(n.children??[]).filter(c=>c.type===1)
  const shape=(a,b)=>a.tag===b.tag&&elements(a).length===elements(b).length&&elements(a).every((n,i)=>shape(n,elements(b)[i]))
  const apply=(text,edits)=>{for(const e of [...edits].sort((a,b)=>b.start-a.start))text=text.slice(0,e.start)+e.replacement+text.slice(e.end);return text}
  try{
    const a=parse(source),b=parse(code),s=a.descriptor,d=b.descriptor
    if(a.errors.length||b.errors.length||!s.script||!d.script||!s.template||!d.template)return none
    const sa=parser.parse(s.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.script.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta)
    if(!safe(sr)||!safe(tr))return none
    const computed=one(tr,'computed'),props=computed?.value?.properties??[],owned=props.filter(p=>/^__sourceKey_[0-9a-f]{12}_slots$/.test(key(p)))
    if(owned.length!==1||!safe(computed.value))return none
    const slot=key(owned[0]),prefix=slot.slice(0,-6)
    if(source.includes(prefix))return none
    const header=ta.program.body.slice(0,3)
    if(header.length!==3||!t.isVariableDeclaration(header[0],{kind:'const'})||!t.isVariableDeclaration(header[1],{kind:'let'})
      ||!t.isFunctionDeclaration(header[2])||header[2].id?.name!==prefix+'_token')return none
    const errors=[],st=dom.parse(s.template.content,{onError:e=>errors.push(e)}),tt=dom.parse(d.template.content,{onError:e=>errors.push(e)})
    if(errors.length||!shape(st,tt))return none
    const matches=[],expectedFor=`${prefix}_item in ${slot} trackby ${prefix}_item.key`
    const walk=(x,y)=>{
      const f=y.props?.filter(p=>p.type===6&&p.name==='s-for'&&p.value?.content===expectedFor)??[]
      if(f.length===1){const binds=x.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content==='key'&&!p.modifiers.length)
        if(binds.length===1&&binds[0].exp)matches.push({source:x,target:y,for:f[0],expr:parser.parseExpression(binds[0].exp.content)})}
      elements(x).forEach((n,i)=>walk(n,elements(y)[i]))
    }
    walk(st,tt)
    if(matches.length!==1)return none
    const row=matches[0],expression=print(row.expr)
    if(/["&\\]/.test(expression))return none
    // Remove precisely the emitted separators, not the caller's whitespace.
    // The codec ends with one newline; leaving it behind adds a blank line on
    // every normalize/repair re-entry even though the regenerated AST matches.
    const headerStart=ta.program.directives.at(-1)?.end??header[0].start
    const headerEnd=header[2].end+1
    if(d.script.content[header[2].end]!=='\n'||props.at(-1)!==owned[0])return none
    const getterStart=owned[0].start-(props.length>1?1:0)
    if(props.length>1&&d.script.content[getterStart]!==',')return none
    const edits=[{start:d.template.loc.start.offset+row.for.loc.start.offset,end:d.template.loc.start.offset+row.for.loc.end.offset,
      replacement:'key="{{'+expression+'}}"',rule:'prepare_source_single_keyed_child_artifact_v41'},
      {start:d.script.loc.start.offset+headerStart,end:d.script.loc.start.offset+headerEnd,
        replacement:'',rule:'prepare_source_single_keyed_child_artifact_v41'},
      {start:d.script.loc.start.offset+getterStart,end:d.script.loc.start.offset+owned[0].end,
        replacement:'',
        rule:'prepare_source_single_keyed_child_artifact_v41'}]
    const analyzed=apply(code,edits),expected=singletonKeyPlan(source,analyzed,require)
    if(expected.proofs.length!==1||expected.proofs[0].names.slots!==slot)return none
    const rebuilt=apply(analyzed,expected.edits),rb=parse(rebuilt)
    if(rb.errors.length||rb.descriptor.template.content!==d.template.content
      ||print(parser.parse(rb.descriptor.script.content,{sourceType:'unambiguous'}))!==print(ta))return none
    return {code:analyzed,edits,applied:true,ownership_proven:true,production_admission:true,
      source_path:expected.proofs[0].source_path,source_key_expression:expression,names:expected.proofs[0].names,
      proof:'source_ast_owner_and_complete_regenerated_script_template_artifact_match',nan_key_epoch_supported:false}
  }catch{return none}
}


