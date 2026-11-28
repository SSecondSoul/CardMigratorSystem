// Isolated prototype: one missing interpolation close on a source-owned root
// conditional class. This is NOT a generic "balance all braces" algorithm.
export function rootClassCloseEdits(code,sources,targets,require){
  const parser=require('@babel/parser'),dom=require('@vue/compiler-dom'),edits=[]
  const key=p=>!p.computed&&(p.key?.name??p.key?.value)
  const one=(o,n)=>{const ps=o?.properties?.filter(p=>key(p)===n)??[];return ps.length===1?ps[0]:null}
  const plain=o=>o?.type==='ObjectExpression'&&o.properties.every(p=>typeof key(p)==='string')
  const reserved=new Set(['data','watch','fire','ref','constructor','prototype','__proto__','template','components'])
  for(const target of targets){
    const candidates=sources.filter(s=>s.scope===target.scope)
    if(candidates.length!==1)continue
    const source=candidates[0]
    try{
      if(!plain(source.owner)||!plain(target.owner)
          ||['mixins','extends','setup','components'].some(n=>one(source.owner,n)||one(target.owner,n)))continue
      const ast=dom.parse(source.text),nodes=ast.children.filter(n=>n.type===1)
      if(nodes.length!==1)continue
      const node=nodes[0]
      if(node.ns!==0||!['div','section','main','article'].includes(node.tag)
          ||node.props.some(p=>p.type===7&&!(p.name==='bind'&&p.arg?.isStatic&&!p.modifiers.length
            &&!['is','key','ref','innerHTML','textContent'].includes(p.arg.content))))continue
      const classes=node.props.filter(p=>p.type===6&&p.name==='class'),
        bindings=node.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.content==='class')
      if(classes.length!==1||bindings.length!==1||bindings[0].modifiers.length||!bindings[0].exp)continue
      const base=classes[0].value?.content,object=parser.parseExpression(bindings[0].exp.content)
      if(!base||!/^[-\w]+(?: [-\w]+)*$/.test(base)||object.type!=='ObjectExpression'||object.properties.length!==1)continue
      const term=object.properties[0],name=key(term),field=term.value?.name
      if(term.type!=='ObjectProperty'||term.computed||!name||!/^[-\w]+$/.test(name)
          ||term.value?.type!=='Identifier'||reserved.has(field))continue
      const props=one(source.owner,'props')?.value,types=one(target.owner,'dataTypes')?.value
      // This initial scope is an explicit source prop on both owners. No
      // guessed fields, computed returns, runtime namespaces or loop aliases.
      const declared=plain(props)?!!one(props,field):props?.type==='ArrayExpression'
        &&props.elements.every(p=>p?.type==='StringLiteral')
        &&new Set(props.elements.map(p=>p.value)).size===props.elements.length
        &&props.elements.some(p=>p.value===field)
      if(!declared||!plain(types)||!one(types,field))continue
      if(one(source.owner,'computed')?.value?.properties?.some(p=>key(p)===field)
          ||one(source.owner,'methods')?.value?.properties?.some(p=>key(p)===field))continue
      const opening=new RegExp('^\\s*<'+node.tag+'\\b').exec(target.text)
      if(!opening)continue
      const tagEnd=target.text.indexOf('>',opening[0].length)
      if(tagEnd<0)continue
      const header=target.text.slice(opening[0].length,tagEnd),attrs=[...header.matchAll(/\sclass\s*=\s*(["'])/g)]
      if(attrs.length!==1)continue
      const attribute=attrs[0],quote=attribute[1],start=opening[0].length+attribute.index+attribute[0].length
      if(!target.text.startsWith(base+'{{',start))continue
      const begin=start+base.length+2,possible=[]
      for(let end=begin;end<tagEnd;end++){
        if(target.text[end]!=='}'||target.text[end+1]!==quote||!/[\s/>]/.test(target.text[end+2]??''))continue
        const complete=target.text[end-1]==='}',expressionEnd=complete?end-1:end
        let exp
        try{exp=parser.parseExpression(target.text.slice(begin,expressionEnd))}catch{continue}
        if(exp.type!=='ConditionalExpression'||exp.consequent.type!=='StringLiteral'
            ||exp.alternate.type!=='StringLiteral'||exp.alternate.value!==''
            ||!/^\s+\S/.test(exp.consequent.value)||exp.consequent.value.trim()!==name)continue
        const test=exp.test
        const direct=test.type==='Identifier'&&test.name===field
        const get=test.type==='CallExpression'&&!test.optional&&test.arguments.length===1
          &&test.arguments[0].type==='StringLiteral'&&test.arguments[0].value===field
          &&test.callee.type==='MemberExpression'&&!test.callee.computed&&test.callee.property.name==='get'
          &&test.callee.object.type==='MemberExpression'&&!test.callee.object.computed
          &&test.callee.object.property.name==='data'&&test.callee.object.object.type==='ThisExpression'
        if(!direct&&!get)continue
        const local=[]
        if(!complete)local.push({start:target.offset+end+1,end:target.offset+end+1,replacement:'}',
          rule:'source_owned_root_class_interpolation_close_v18'})
        if(get)local.push({start:target.offset+begin+test.start,end:target.offset+begin+test.end,replacement:field,
          rule:'source_owned_root_class_data_path_v18'})
        if(local.length)possible.push(local)
      }
      if(possible.length===1)edits.push(...possible[0])
    }catch{/* Only complete source AST and exact class/condition proof may edit. */}
  }
  return edits
}
