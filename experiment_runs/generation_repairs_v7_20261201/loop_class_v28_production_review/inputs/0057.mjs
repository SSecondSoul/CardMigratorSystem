// Static JS literal decoding with UTF-16 boundary maps. Unsupported escapes
// remain read-only; callers must still validate the actual cooked template.
export function decodeStaticTemplate(raw,cooked,quote){
  const map=[0];let text='',at=0
  function add(value,end){
    const start=text.length;text+=value
    for(let p=start+1;p<text.length;p++)map[p]=null
    map[text.length]=end
  }
  while(at<raw.length){
    map[text.length]=at
    const start=at,c=raw[at++]
    if(c!=='\\'){
      if(quote==='`'&&c==='\r'){
        if(raw[at]==='\n')at++
        add('\n',at)
      }else add(c,at)
      continue
    }
    if(at>=raw.length)return null
    const escape=raw[at++]
    if(escape==='\n'){map[text.length]=at;continue}
    if(escape==='\r'){
      if(raw[at]==='\n')at++
      map[text.length]=at;continue
    }
    const simple={b:'\b',f:'\f',n:'\n',r:'\r',t:'\t',v:'\v'}
    if(Object.hasOwn(simple,escape)){add(simple[escape],at);continue}
    if(escape==='0'){
      if(/[0-9]/.test(raw[at]??''))return null
      add('\0',at);continue
    }
    if(/[1-9]/.test(escape))return null
    if(escape==='x'){
      const digits=raw.slice(at,at+2)
      if(!/^[0-9a-fA-F]{2}$/.test(digits))return null
      at+=2;add(String.fromCharCode(parseInt(digits,16)),at);continue
    }
    if(escape==='u'){
      if(raw[at]==='{'){
        const match=/^\{([0-9a-fA-F]{1,6})\}/.exec(raw.slice(at))
        if(!match||parseInt(match[1],16)>0x10ffff)return null
        at+=match[0].length;add(String.fromCodePoint(parseInt(match[1],16)),at)
      }else{
        const digits=raw.slice(at,at+4)
        if(!/^[0-9a-fA-F]{4}$/.test(digits))return null
        at+=4;add(String.fromCharCode(parseInt(digits,16)),at)
      }
      continue
    }
    // JS NonEscapeCharacter, including escaped quotes, slash, backtick and $.
    if(at<=start+1)return null
    add(escape,at)
  }
  return text===cooked?{text,map}:null
}

export function encodeTemplateFragment(text,quote){
  let raw=text.replace(/\\/g,'\\\\').replace(/\0/g,'\\x00').replace(/\r/g,'\\r')
  if(quote==='`')return raw.replace(/`/g,'\\`').replace(/\$\{/g,'\\${')
  raw=raw.replace(/\n/g,'\\n').replace(/\u2028/g,'\\u2028').replace(/\u2029/g,'\\u2029')
  return raw.split(quote).join('\\'+quote)
}

export function mapTemplateEdit(edit,region){
  const begin=edit.start-region.offset,end=edit.end-region.offset,map=region.literalMap
  if(begin<0||end<begin||end>region.text.length||!map||map[begin]==null||map[end]==null)return null
  return {...edit,start:region.offset+map[begin],end:region.offset+map[end],
    replacement:encodeTemplateFragment(edit.replacement,region.literalQuote)}
}


