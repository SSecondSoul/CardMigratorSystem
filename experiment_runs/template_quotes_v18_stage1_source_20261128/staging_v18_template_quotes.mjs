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
      if(['script','style','textarea','pre'].includes(opening[1].toLowerCase())){valid=false;break}
      pos+=opening[0].length
      while(pos<text.length&&valid){
        while(/\s/.test(text[pos]??'')&&pos<text.length)pos++
        if(text[pos]==='>'){pos++;break}
        if(text.startsWith('/>',pos)){pos+=2;break}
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
    }
    if(valid)edits.push(...local)
  }
  return edits
}
