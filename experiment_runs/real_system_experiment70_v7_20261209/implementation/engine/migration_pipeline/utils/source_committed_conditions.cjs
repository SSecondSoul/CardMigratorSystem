'use strict';
// Compile existing Target conditions, not a Vue component or its business code.
// Caller still needs complete source/owner, purity and artifact proofs.
function conditionSnapshotPlan(template,options,require){
  const none=reason=>({eligible:false,edits:[],reason,production_admission:false})
  const dom=require('@vue/compiler-dom'),parser=require('@babel/parser'),t=require('@babel/types'),generate=require('@babel/generator').default
  try{
    require('san').parseTemplate(template)
    const errors=[],root=dom.parse(template,{onError:e=>errors.push(e)})
    if(errors.length)return none('target_template_parse')
    const field=options.field,fields=new Set(options.fields),methods=new Set(options.methods??[])
    const identifier=s=>typeof s==='string'&&/^[A-Za-z_$][\w$]*$/.test(s)
    const forbidden=new Set(['constructor','prototype','__proto__'])
    if(!identifier(field)||fields.has(field)||methods.has(field)||template.includes(field))return none('private_field_collision')
    const edits=[],conditions=[],requiredMethods=new Set();let count=0,locals=0
    const quoted=value=>'"'+value.replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;')+'"'
    const attr=(n,name)=>{const xs=n.props?.filter(p=>p.type===6&&p.name===name)??[];if(xs.length>1)throw Error('duplicate_directive');return xs[0]}
    const text=p=>p?.value?.content??''
    const elements=n=>(n.children??[]).filter(c=>c.type===1)
    const hasCondition=n=>!!(attr(n,'s-if')||attr(n,'s-elif'))||elements(n).some(hasCondition)
    function expression(raw,scope){
      const ast=parser.parseExpression(raw)
      function lower(n){
        if(t.isIdentifier(n)){
          if(scope.has(n.name))return t.identifier(scope.get(n.name))
          if(n.name==='undefined'&&!fields.has(n.name))return t.unaryExpression('void',t.numericLiteral(0))
          if(!fields.has(n.name)||forbidden.has(n.name))throw Error('unknown_condition_field:'+n.name)
          return t.callExpression(t.memberExpression(t.memberExpression(t.identifier('c'),t.identifier('data')),t.identifier('get')),[t.stringLiteral(n.name)])
        }
        if(t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n))return t.cloneNode(n)
        if(t.isMemberExpression(n)&&!n.optional){
          const property=n.computed?lower(n.property):t.stringLiteral(n.property.name)
          if(!n.computed&&forbidden.has(n.property.name)||n.computed&&t.isStringLiteral(n.property)&&forbidden.has(n.property.value))throw Error('condition_reflection')
          return t.callExpression(t.identifier('__member'),[lower(n.object),t.arrowFunctionExpression([],property)])
        }
        if(t.isUnaryExpression(n)&&['!','+','-','typeof'].includes(n.operator))return t.unaryExpression(n.operator,lower(n.argument))
        if(t.isBinaryExpression(n)&&['+','-','*','/','%','==','!=','===','!==','<','>','<=','>='].includes(n.operator))return t.binaryExpression(n.operator,lower(n.left),lower(n.right))
        if(t.isLogicalExpression(n)&&['&&','||','??'].includes(n.operator))return t.logicalExpression(n.operator,lower(n.left),lower(n.right))
        if(t.isConditionalExpression(n))return t.conditionalExpression(lower(n.test),lower(n.consequent),lower(n.alternate))
        if(t.isArrayExpression(n)&&!n.elements.some(t.isSpreadElement))return t.arrayExpression(n.elements.map(value=>value?lower(value):null))
        if(t.isObjectExpression(n)&&n.properties.every(p=>t.isObjectProperty(p)&&!p.computed&&!forbidden.has(p.key.name??p.key.value)))
          return t.objectExpression(n.properties.map(p=>t.objectProperty(t.cloneNode(p.key),lower(p.value))))
        if(t.isCallExpression(n)&&!n.optional&&t.isIdentifier(n.callee)&&methods.has(n.callee.name)
          &&!fields.has(n.callee.name)&&!n.arguments.some(t.isSpreadElement)){
          requiredMethods.add(n.callee.name)
          return t.callExpression(t.memberExpression(t.identifier('c'),t.stringLiteral(n.callee.name),true),n.arguments.map(lower))
        }
        throw Error('condition_expression_unproven:'+n.type)
      }
      return generate(lower(ast),{compact:true,comments:false}).code
    }
    const replace=(p,replacement)=>edits.push({start:p.loc.start.offset,end:p.loc.end.offset,replacement,rule:'committed_condition_snapshot_v48'})
    function body(nodes,scope,map,access){
      let code=''
      const rows=nodes.filter(n=>n.type===1)
      for(let index=0;index<rows.length;index++){
        const node=rows[index],first=attr(node,'s-if')
        if(attr(node,'s-elif')||attr(node,'s-else'))throw Error('orphan_conditional_branch')
        if(first){
          const chain=[node]
          while(index+1<rows.length&&(attr(rows[index+1],'s-elif')||attr(rows[index+1],'s-else'))){chain.push(rows[++index]);if(attr(chain.at(-1),'s-else'))break}
          for(let i=0;i<chain.length;i++){
            const branch=chain[i],test=attr(branch,i?'s-elif':'s-if')
            if(attr(branch,'s-for'))throw Error('same_node_condition_and_loop_precedence')
            if(test){
              const key='if'+count++,value='__test'+locals++,expr=expression(text(test),scope),read=access+"['"+key+"']"
              replace(test,test.name+'='+quoted(read))
              conditions.push({key,expression:text(test),location:test.loc.start.offset})
              const inside=`const ${value}=!!(${expr});${map}[${JSON.stringify(key)}]=${value};if(${value}){${body(branch.children??[],scope,map,access)}}`
              if(i===0)code+='{'+inside
              else code+='else{'+inside
            }else code+='else{'+body(branch.children??[],scope,map,access)
          }
          code+='}'.repeat(chain.length)
        }else code+=normal(node,scope,map,access)
      }
      return code
    }
    function normal(node,scope,map,access){
      const loop=attr(node,'s-for')
      if(loop&&hasCondition(node)){
        const match=/^([A-Za-z_$][\w$]*)(?:\s*,\s*([A-Za-z_$][\w$]*))?\s+in\s+([\s\S]+?)(\s+trackby\s+[\s\S]+)?$/.exec(text(loop).trim())
        if(!match)throw Error('loop_scope_unproven')
        const key='for'+count++,item='__item'+locals++,position='__index'+locals++,child='__flags'+locals++
        const indexName=match[2]??field+'_index'+locals++
        if(match[1]===indexName)throw Error('loop_alias_collision')
        const value=expression(match[3],scope),inner=new Map(scope);inner.set(match[1],item);inner.set(indexName,position)
        if(!match[2])replace(loop,'s-for='+quoted(match[1]+','+indexName+' in '+match[3]+(match[4]??'')))
        return `${map}[${JSON.stringify(key)}]=__each(${value},(${item},${position})=>{const ${child}=Object.create(null);${body(node.children??[],inner,child,access+"['"+key+"']["+indexName+']')}return ${child}});`
      }
      return body(node.children??[],scope,map,access)
    }
    const emitted=body(root.children??[],new Map(),'out',field)
    const getter=`function(c){const __member=(value,key)=>value==null?undefined:value[key()];const __each=(value,visit)=>{const result=Object.create(null);if(Array.isArray(value)){for(let i=0;i<value.length;i++)result[i]=visit(value[i],i)}else if(value&&typeof value==='object'){for(const key of Object.keys(value))if(value[key]!=null)result[key]=visit(value[key],key)}return result};const out=Object.create(null);${emitted}return out}`
    parser.parseExpression('('+getter+')')
    let compiled=template
    for(const e of [...edits].sort((a,b)=>b.start-a.start))compiled=compiled.slice(0,e.start)+e.replacement+compiled.slice(e.end)
    require('san').parseTemplate(compiled)
    return {eligible:true,edits,template:compiled,getter,conditions,required_methods:[...requiredMethods],field,
      business_code_modified:false,production_admission:false}
  }catch(e){return none(e.message)}
}

exports.conditionSnapshotPlan=conditionSnapshotPlan;
