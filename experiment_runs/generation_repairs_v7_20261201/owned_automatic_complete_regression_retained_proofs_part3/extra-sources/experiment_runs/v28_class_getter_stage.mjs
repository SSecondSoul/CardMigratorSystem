// Source-owned finite string getter used by a lost dynamic-class binding.
// No getter generation, arbitrary class evaluation or DOM metric filtering.
import {templateRegions,mapRegionPlans} from '../migration_system/browser/attribute-syntax.mjs'

export function sourceFiniteGetterClassEdits(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    traverse=require('@babel/traverse').default,dom=require('@vue/compiler-dom'),
    {one,safe,sourceParent,registered,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
    generate=require('@babel/generator').default
  const ordinary=k=>typeof k==='string'&&/^[A-Za-z][\w]*$/.test(k)
    &&!['__proto__','prototype','constructor','data','watch','fire'].includes(k)
  const tag=name=>name.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()
  const attr=(n,name)=>{const ps=n.props.filter(p=>p.type===6&&p.name===name);return ps.length===1?ps[0]:null}
  const plainText=p=>p?.value?.content??''
  const elements=n=>(n.children??[]).filter(c=>c.type===1)
  const print=n=>generate(clean(n),{compact:true,comments:false}).code
  const fn=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.async&&!n.generator&&!n.params.length&&!n.body.directives?.length
  function fieldSet(o,vue){
    const set=new Set(),p=one(o,vue?'props':'dataTypes')?.value
    if(safe(p))for(const entry of p.properties){if(!ordinary(key(entry)))return null;set.add(key(entry))}
    else if(vue&&t.isArrayExpression(p))for(const n of p.elements){if(!t.isStringLiteral(n)||!ordinary(n.value))return null;set.add(n.value)}
    else if(p)return null
    const data=one(o,vue?'data':'initData')
    if(data){if(!fn(data)||data.body.body.length!==1||!t.isReturnStatement(data.body.body[0])||!safe(data.body.body[0].argument))return null
      for(const p of data.body.body[0].argument.properties){if(!ordinary(key(p))||set.has(key(p))&&vue)return null;set.add(key(p))}}
    return set
  }
  function normalize(node,fields,vue,render=false){
    if(!node)throw Error('missing_expression')
    if(t.isStringLiteral(node)||t.isNumericLiteral(node)||t.isBooleanLiteral(node)||t.isNullLiteral(node))return t.cloneNode(node,true)
    if(vue&&t.isMemberExpression(node)&&!node.computed&&t.isThisExpression(node.object)&&fields.has(node.property.name))return t.identifier(node.property.name)
    if(!vue&&t.isCallExpression(node)&&!node.optional&&node.arguments.length===1&&t.isStringLiteral(node.arguments[0])
      &&fields.has(node.arguments[0].value)&&t.isMemberExpression(node.callee)&&!node.callee.computed
      &&t.isIdentifier(node.callee.property,{name:'get'})&&t.isMemberExpression(node.callee.object)&&!node.callee.object.computed
      &&t.isThisExpression(node.callee.object.object)&&t.isIdentifier(node.callee.object.property,{name:'data'}))return t.identifier(node.arguments[0].value)
    if(render&&t.isIdentifier(node)&&fields.has(node.name))return t.cloneNode(node)
    if(t.isUnaryExpression(node)&&['!','+','-'].includes(node.operator))return t.unaryExpression(node.operator,normalize(node.argument,fields,vue,render))
    if(t.isBinaryExpression(node)&&['+','-','*','/','%','===','!==','==','!=','>','<','>=','<='].includes(node.operator))
      return t.binaryExpression(node.operator,normalize(node.left,fields,vue,render),normalize(node.right,fields,vue,render))
    if(t.isLogicalExpression(node)&&['&&','||'].includes(node.operator))return t.logicalExpression(node.operator,normalize(node.left,fields,vue,render),normalize(node.right,fields,vue,render))
    throw Error('unknown_class_condition')
  }
  function getterTree(getter,fields,vue){
    if(!fn(getter))throw Error('unknown_getter')
    let budget=0
    const value=n=>{
      if(++budget>80)throw Error('class_tree_too_large')
      if(t.isStringLiteral(n)&&/^[-\w ]+$/.test(n.value))return {text:n.value.trim()}
      if(t.isConditionalExpression(n))return {test:print(normalize(n.test,fields,vue)),yes:value(n.consequent),no:value(n.alternate)}
      throw Error('nonfinite_class_value')
    }
    const sequence=(statements,tail=null)=>{
      let result=tail
      for(let i=statements.length-1;i>=0;i--){const s=statements[i]
        if(t.isReturnStatement(s))result=value(s.argument)
        else if(t.isIfStatement(s)){
          const branch=n=>sequence(t.isBlockStatement(n)?n.body:[n],result)
          const yes=branch(s.consequent),no=s.alternate?branch(s.alternate):result
          if(!yes||!no)throw Error('non_total_class_getter')
          result={test:print(normalize(s.test,fields,vue)),yes,no}
        }else throw Error('effectful_class_getter')
      }
      return result
    }
    const result=sequence(getter.body.body)
    const leaves=n=>n?.text!==undefined?1:n?leaves(n.yes)+leaves(n.no):100
    if(leaves(result)>16)throw Error('class_tree_too_large')
    return result
  }
  const tokens=tree=>{const values=new Set();const visit=n=>n.text!==undefined?n.text.split(/\s+/).filter(Boolean).forEach(k=>values.add(k)):(visit(n.yes),visit(n.no));visit(tree);return [...values].sort()}
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return []
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta)
    // A later top-level mutation of a child definition could replace the very
    // getter being proved. Only inert option creation and the export are known.
    const bindings=new Set(sa.program.body.filter(n=>t.isVariableDeclaration(n,{kind:'const'})).flatMap(n=>n.declarations)
      .filter(n=>t.isIdentifier(n.id)).map(n=>n.id.name))
    const inert=n=>t.isFunctionExpression(n)||t.isArrowFunctionExpression(n)||t.isObjectMethod(n)&&n.kind==='method'
      ||t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
      ||t.isTemplateLiteral(n)&&!n.expressions.length
      ||t.isIdentifier(n)&&(bindings.has(n.name)||['String','Number','Boolean','Object','Array'].includes(n.name))
      ||t.isArrayExpression(n)&&n.elements.every(v=>v&&inert(v))
      ||safe(n)&&n.properties.every(p=>t.isObjectMethod(p)?inert(p):t.isObjectProperty(p)&&inert(p.value))
    for(const n of sa.program.body){
      const exportWrite=t.isExpressionStatement(n)&&t.isAssignmentExpression(n.expression,{operator:'='})
        &&t.isMemberExpression(n.expression.left)&&!n.expression.left.computed&&t.isIdentifier(n.expression.left.object,{name:'module'})
        &&t.isIdentifier(n.expression.left.property,{name:'exports'})&&inert(n.expression.right)
      if(!(t.isVariableDeclaration(n,{kind:'const'})&&n.declarations.every(d=>t.isIdentifier(d.id)&&inert(d.init)))
        &&!(t.isExportDefaultDeclaration(n)&&inert(n.declaration))&&!exportWrite)return []
    }
    let native=true,binding
    traverse(ta,{Program(p){binding=p.scope.getBinding('san');if(p.scope.getBinding('require')||p.scope.getBinding('module'))native=false}})
    traverse(sa,{Program(p){if(p.scope.getBinding('module'))native=false}})
    const runtime=binding?.path.node.init
    if(!native||binding?.kind!=='const'||!binding.constant||!t.isCallExpression(runtime)||!t.isIdentifier(runtime.callee,{name:'require'})
      ||runtime.arguments.length!==1||!t.isStringLiteral(runtime.arguments[0],{value:'san'})||!safe(sr)||!safe(tr))return []
    if(binding.referencePaths.some(p=>{const q=p.parentPath
      return !q.isMemberExpression()||q.node.computed||q.node.object!==p.node
        ||!['defineComponent','DataTypes','parseExpr','nextTick'].includes(q.node.property.name)
        ||q.node.property.name!=='DataTypes'&&(!q.parentPath.isCallExpression()||q.parentPath.node.callee!==q.node)
    }))return []
    traverse(ta,{AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object;if(t.isIdentifier(n,{name:'san'}))native=false}})
    if(!native)return []
    const sources=templateRegions(source,require,true),targets=templateRegions(code,require),queue=[[sr,tr]],seen=new Set(),plans=[]
    while(queue.length){const [s,d]=queue.shift();if(seen.has(d))continue;seen.add(d)
      if(!safe(s)||!safe(d)||['mixins','extends','setup','directives','render'].some(k=>one(s,k)||one(d,k)))continue
      const registry=one(s,'components')?.value
      if(safe(registry))for(const p of registry.properties){const name=tag(key(p)),left=registered(sa,s,name,false),right=registered(ta,d,name,true);if(left&&right)queue.push([left.object,right.object])}
      // A broken parent runtime option is not evidence about a separately
      // registered child's own Data API. Keep that parent's error untouched,
      // and prove each child independently instead of losing its class repair.
      if(['data','watch','fire'].some(k=>one(d,k)))continue
      const left=sources.filter(r=>r.owner?.start===s.start),right=targets.filter(r=>r.owner?.start===d.start),sf=fieldSet(s,true),tf=fieldSet(d,false)
      if(left.length!==1||right.length!==1||!sf||!tf)continue
      const allowed=new Set([...sf].filter(k=>tf.has(k))),errors=[]
      const sourceTree=dom.parse(left[0].text,{onError:e=>errors.push(e)}),targetTree=dom.parse(right[0].text,{onError:e=>errors.push(e)})
      if(errors.length)continue
      const pair=(u,v)=>{
        if(u.tag!==v.tag||elements(u).length!==elements(v).length)return
        // Prove each enclosing conditional's complete expression and kind.
        // Loop aliases and slots still need a separate scope proof.
        const scope=(n,vue)=>{
          const result=[]
          for(const p of n.props??[]){
            if(p.type===7&&['for','slot'].includes(p.name)||p.type===6&&p.name==='s-for')return null
            const kind=p.type===7&&['if','else-if','else'].includes(p.name)?p.name:
              p.type===6&&['s-if','s-else-if','s-else'].includes(p.name)?p.name.slice(2):null
            if(!kind)continue
            if(kind==='else')result.push([kind])
            else try{result.push([kind,print(normalize(parser.parseExpression(vue?p.exp?.content:p.value?.content),allowed,vue,true))])}catch{return null}
          }
          return JSON.stringify(result)
        }
        const ss=scope(u,true),ts=scope(v,false)
        if(ss===null||ts===null||ss!==ts)return
        if(u.type===1){const bindings=u.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content==='class'&&!p.modifiers.length),
          sourceStatic=attr(u,'class'),targetStatic=attr(v,'class'),lost=attr(v,'s-class')
          if(bindings.length===1&&targetStatic?.value&&lost?.value&&plainText(sourceStatic)===plainText(targetStatic))try{
            const name=bindings[0].exp?.content
            if(!ordinary(name)||sf.has(name)||tf.has(name)||one(one(s,'methods')?.value,name)||one(d,name))throw Error('ambiguous_getter_namespace')
            const sourceGetter=one(one(s,'computed')?.value,name),targetGetter=one(one(d,'computed')?.value,name),
              before=getterTree(sourceGetter,allowed,true),after=getterTree(targetGetter,allowed,false)
            if(JSON.stringify(before)!==JSON.stringify(after))throw Error('getter_behavior_differs')
            const rawMap=lost.value.content.trim().replace(/^\{\{([\s\S]*)\}\}$/, '$1').replace(/^\{=([\s\S]*)=\}$/, '$1'),
              map=parser.parseExpression('({'+rawMap+'})'),keys=[]
            if(!safe(map)||map.properties.some(p=>!t.isObjectProperty(p)||!ordinary(key(p))))throw Error('unknown_lost_class_map')
            for(const p of map.properties){normalize(p.value,allowed,false,true);keys.push(key(p))}
            if(JSON.stringify([...new Set(keys)].sort())!==JSON.stringify(tokens(before)))throw Error('different_class_universe')
            const quote=targetStatic.value.loc.source[0],value=plainText(targetStatic),replacement=(value?value+' ':'')+'{{'+name+'}}'
            if(!['"',"'"].includes(quote)||targetStatic.value.loc.source.at(-1)!==quote||targetStatic.value.loc.source.slice(1,-1)!==value||/[&\\]/.test(value))throw Error('encoded_class_value')
            plans.push({start:right[0].offset+targetStatic.value.loc.start.offset+1,end:right[0].offset+targetStatic.value.loc.end.offset-1,replacement,rule:'source_finite_string_getter_class_v28'},
              {start:right[0].offset+lost.loc.start.offset,end:right[0].offset+lost.loc.end.offset,replacement:'',rule:'source_finite_string_getter_class_v28'})
          }catch{/* Keep every unproved class/getter untouched. */}
        }
        elements(u).forEach((c,i)=>pair(c,elements(v)[i]))
      }
      pair(sourceTree,targetTree)
    }
    return mapRegionPlans(plans,targets)
  }catch{return []}
}
