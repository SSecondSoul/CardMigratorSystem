// Grammar-only prototype. Not imported by the shipping normalizer until its
// frozen regression run is complete and this helper has independent evidence.
export function interpolationQuoteEdits(code, regions, require) {
  const parser=require('@babel/parser'),generate=require('@babel/generator').default,
    jsesc=require('jsesc'),edits=[]
  const stable=node=>JSON.stringify(node,(k,v)=>['start','end','loc','extra','leadingComments',
    'trailingComments','innerComments','comments'].includes(k)?undefined:v)
  function boundary(text,start){
    let end=text.indexOf('}}',start)
    for(let tries=0;end>=0&&end-start<=16000&&tries<100;tries++,end=text.indexOf('}}',end+1)){
      try{return {end,ast:parser.parseExpression(text.slice(start,end))}}catch{}
    }
    return null
  }
  function rendered(ast,quote){
    function visit(node){
      if(!node||typeof node!=='object')return
      if(node.type==='StringLiteral'){
        let raw=jsesc(node.value,{quotes:quote==='"'?'single':'double',wrap:true,minimal:true})
        raw=raw.split(quote).join(quote==='"'?'\\x22':'\\x27')
        node.extra={raw,rawValue:node.value}
      }
      for(const [name,value] of Object.entries(node))if(!['loc','extra','comments'].includes(name)){
        if(Array.isArray(value))value.forEach(visit);else if(value&&typeof value==='object')visit(value)
      }
    }
    const before=stable(ast)
    visit(ast)
    const raw=generate(ast,{compact:true,comments:false}).code
    // Regular expressions/templates can still contain the HTML quote. They
    // require a different serializer; do not escape arbitrary expression bytes.
    if(raw.includes(quote)||stable(parser.parseExpression(raw))!==before)return null
    return raw
  }
  function directive(value,name,quote){
    if(name==='s-for'){
      const loop=/^\s*([A-Za-z_$][\w$]*)(?:\s*,\s*([A-Za-z_$][\w$]*))?\s+in\s+([\s\S]+?)(?:\s+trackby\s+([\s\S]+))?\s*$/.exec(value)
      if(!loop)return null
      const collection=rendered(parser.parseExpression(loop[3]),quote),
        track=loop[4]===undefined?null:rendered(parser.parseExpression(loop[4]),quote)
      if(collection===null||(loop[4]!==undefined&&track===null))return null
      return loop[1]+(loop[2]?', '+loop[2]:'')+' in '+collection+(track===null?'':' trackby '+track)
    }
    const prefix=name.startsWith('on-')?/^\s*((?:(?:stop|prevent):)*)/.exec(value)?.[1]??'':''
    const body=prefix?value.trimStart().slice(prefix.length):value
    const result=rendered(parser.parseExpression(body),quote)
    return result===null?null:prefix+result
  }
  for(const region of regions){
    const text=region.text,local=[]
    let pos=0,valid=true
    while(pos<text.length&&valid){
      if(text.startsWith('<!--',pos)){
        const end=text.indexOf('-->',pos+4);if(end<0){valid=false;break}pos=end+3;continue
      }
      if(text.startsWith('{{',pos)){
        const value=boundary(text,pos+2);if(!value){valid=false;break}pos=value.end+2;continue
      }
      if(text[pos]!=='<'){pos++;continue}
      const opening=/^<([A-Za-z][\w:-]*)\b/.exec(text.slice(pos))
      if(!opening){const end=text.indexOf('>',pos+1);if(end<0){valid=false;break}pos=end+1;continue}
      const rawText=opening[1].toLowerCase()==='textarea'
      if(['script','style'].includes(opening[1].toLowerCase())){valid=false;break}
      pos+=opening[0].length
      let selfClosed=false
      while(pos<text.length&&valid){
        while(/\s/.test(text[pos]??'')&&pos<text.length)pos++
        if(text[pos]==='>'){pos++;break}
        if(text.startsWith('/>',pos)){pos+=2;selfClosed=true;break}
        const name=/^[^\s<>'"=/]+/.exec(text.slice(pos))
        if(!name){valid=false;break}pos+=name[0].length
        while(/\s/.test(text[pos]??'')&&pos<text.length)pos++
        if(text[pos]!=='=')continue
        pos++;while(/\s/.test(text[pos]??'')&&pos<text.length)pos++
        const quote=text[pos]
        if(!['"',"'"].includes(quote)){
          const value=/^[^\s<>]+/.exec(text.slice(pos))
          if(!value||/[{}'"]/.test(value[0])){valid=false;break}pos+=value[0].length;continue
        }
        pos++
        if(['s-if','s-elif','s-for'].includes(name[0])||name[0].startsWith('on-')){
          const begin=pos
          let value=null
          for(let end=begin;end<text.length&&end-begin<=16000;end++){
            if(text[end]!==quote||!/[\s/>]/.test(text[end+1]??''))continue
            try{const raw=text.slice(begin,end),replacement=directive(raw,name[0],quote)
              if(replacement===null)continue
              value={end,raw,replacement};break}catch{}
          }
          if(!value){
            const first=text.indexOf(quote,begin)
            if(first>=begin&&!text.slice(begin,first).trim()&&/[\\s/>]/.test(text[first+1]??'')){
              pos=first+1;continue
            }
            valid=false;break
          }
          if(value.raw.includes(quote))local.push({start:region.offset+begin,end:region.offset+value.end,
            replacement:value.replacement,rule:'parsed_directive_quote_escape_v18'})
          pos=value.end+1;continue
        }
        let closed=false
        while(pos<text.length){
          if(text.startsWith('{{',pos)){
            const begin=pos+2,value=boundary(text,begin)
            if(!value){valid=false;break}
            const original=text.slice(begin,value.end)
            if(original.includes(quote)){
              const replacement=rendered(value.ast,quote)
              if(replacement!==null)local.push({start:region.offset+begin,end:region.offset+value.end,
                replacement,rule:'parsed_interpolation_quote_escape_v18'})
            }
            pos=value.end+2;continue
          }
          if(text[pos]===quote){pos++;closed=true;break}
          pos++
        }
        if(!closed){valid=false;break}
      }
      if(valid&&rawText&&!selfClosed){
        const close=/<\\/textarea\\s*>/i.exec(text.slice(pos))
        if(!close){valid=false;break}pos+=close.index+close[0].length
      }
    }
    if(valid)edits.push(...local)
  }
  return edits
}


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

