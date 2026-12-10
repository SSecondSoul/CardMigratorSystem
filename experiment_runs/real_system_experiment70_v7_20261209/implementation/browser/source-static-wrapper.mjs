// Remove only one invented inert native wrapper around an exact static Source
// subtree.  No Source template/code replacement, no event removal or DOM waiver.
export function sourceStaticWrapperEdits(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),{isHTMLTag}=require('@vue/shared')
  const elements=n=>(n.children??[]).filter(c=>c.type===1)
  const live=n=>(n.children??[]).filter(c=>c.type!==3&&(c.type!==2||c.content.trim()))
  const shape=(a,b)=>a.tag===b.tag&&elements(a).length===elements(b).length&&elements(a).every((n,i)=>shape(n,elements(b)[i]))
  const staticTree=n=>{
    if(n.type===2)return ['text',n.content]
    if(n.type!==1||!isHTMLTag(n.tag)||['script','style','pre','textarea','input','select','option','canvas','iframe','video','audio'].includes(n.tag))return null
    if(n.props.some(p=>p.type!==6||p.name==='ref'||p.name==='key'||/^on-|^s-|^v-|^@|^:/.test(p.name)||/[{}]/.test(p.value?.content??'')))return null
    const attrs=n.props.map(p=>[p.name,p.value?.content??null])
    if(new Set(attrs.map(p=>p[0])).size!==attrs.length)return null
    const children=live(n).map(staticTree)
    return children.some(n=>n===null)?null:[n.tag,attrs.sort((a,b)=>a[0].localeCompare(b[0])),children]
  }
  const scope=(n,vue)=>{
    const result=[]
    for(const p of n.props??[]){
      if(p.type===7&&['for','slot'].includes(p.name)||p.type===6&&p.name==='s-for')return null
      const kind=p.type===7&&['if','else-if','else'].includes(p.name)?p.name:
        p.type===6&&['s-if','s-else-if','s-else'].includes(p.name)?p.name.slice(2):null
      if(kind)result.push([kind,kind==='else'?'':(vue?p.exp?.content:p.value?.content)?.trim()])
    }
    return JSON.stringify(result)
  }
  try{
    const a=parse(source),b=parse(code)
    if(a.errors.length||b.errors.length||!a.descriptor.template||!b.descriptor.template)return []
    const errors=[],s=dom.parse(a.descriptor.template.content,{onError:e=>errors.push(e)}),d=dom.parse(b.descriptor.template.content,{onError:e=>errors.push(e)})
    if(errors.length)return []
    const proposals=[]
    const visit=(u,v,valid=true)=>{
      const ss=scope(u,true),ts=scope(v,false)
      valid=valid&&ss!==null&&ts!==null&&ss===ts
      if(!valid)return
      const only=live(v),inert=v.type===1&&['div','span','section','article','header','footer'].includes(v.tag)
        &&v.props.length===1&&v.props[0].type===6&&v.props[0].name==='class'
        &&/^[-A-Za-z_\w ]+$/.test(v.props[0].value?.content??'')
      if(inert&&only.length===1&&only[0].type===1){
        const before=staticTree(u),inside=staticTree(only[0])
        if(before&&inside&&JSON.stringify(before)===JSON.stringify(inside))proposals.push({wrapper:v,child:only[0]})
      }
      const x=elements(u),y=elements(v)
      if(u.tag===v.tag&&x.length===y.length)x.forEach((n,i)=>visit(n,y[i],valid))
    }
    visit(s,d)
    // Whole outer element shape must be repaired by this one exact unwrap.
    // Multiple ambiguous wrappers/other structural changes remain unmodified.
    if(proposals.length!==1)return []
    const {wrapper,child}=proposals[0]
    const project=n=>n===wrapper?project(child):({...n,children:(n.children??[]).map(project)})
    if(!shape(s,project(d)))return []
    const base=b.descriptor.template.loc.start.offset
    if(!wrapper.loc.source.startsWith('<'+wrapper.tag)||!wrapper.loc.source.endsWith('</'+wrapper.tag+'>'))return []
    return [{start:base+wrapper.loc.start.offset,end:base+child.loc.start.offset,replacement:'',rule:'source_exact_static_subtree_wrapper_v30'},
      {start:base+child.loc.end.offset,end:base+wrapper.loc.end.offset,replacement:'',rule:'source_exact_static_subtree_wrapper_v30'}]
  }catch{return []}
}


