// Development proposal: a keyed source component loop misplaced on its static
// single-child wrapper. Not a component compiler or a general VNode-key adapter.
import {templateRegions,mapRegionPlans} from '../migration_system/browser/attribute-syntax.mjs'

export function componentLoopPlacementEdits(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    dom=require('@vue/compiler-dom'),generate=require('@babel/generator').default,
    {one,safe,sourceParent,registered,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const canon=text=>generate(clean(parser.parseExpression(text)),{compact:true,comments:false}).code;
  const tag=name=>name.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase();
  const live=n=>(n.children??[]).filter(c=>c.type!==3&&(c.type!==2||c.content.trim()));
  const rows=text=>{const result=[];function visit(n,path,ancestors){let i=0;for(const c of n.children??[])if(c.type===1){
    const here=path+'/'+c.tag+'['+i+++']';result.push({node:c,path:here,ancestors});visit(c,here,[...ancestors,c]);}}
    visit(dom.parse(text),'',[]);return result;};
  const raw=(n,name)=>n.props.filter(p=>p.type===6&&p.name===name);
  const directives=(n,name)=>n.props.filter(p=>p.type===7&&p.name===name);
  const bound=(n,name)=>directives(n,'bind').filter(p=>p.arg?.isStatic&&p.arg.content===name&&!p.modifiers.length);
  const loop=text=>{const m=/^\s*\(?\s*([A-Za-z][\w]*)\s*(?:,\s*([A-Za-z][\w]*))?\s*\)?\s+in\s+([A-Za-z][\w]*(?:\.[A-Za-z][\w]*)*)(?:\s+trackby\s+([A-Za-z][\w]*(?:\.[A-Za-z][\w]*)*))?\s*$/.exec(text??'');
    return m&&{aliases:[m[1],m[2]].filter(Boolean),collection:m[3],track:m[4]};};
  const signature=(n,vue)=>JSON.stringify(n.props.filter(p=>vue?p.type===7&&['for','if','else-if','else'].includes(p.name):
      p.type===6&&['s-for','s-if','s-else-if','s-else'].includes(p.name)).map(p=>{
    const kind=vue?p.name:p.name.slice(2),text=(vue?p.exp?.content:p.value?.content)??'';
    if(kind==='for'){const l=loop(text);if(!l)throw Error('unsupported_scope');return [kind,l.aliases,l.collection];}
    return [kind,text?canon(text):''];}));
  const staticAttrs=(n,omit=[])=>{
    if(n.props.some(p=>p.type!==6||!omit.includes(p.name)&&(/^on-|^s-/.test(p.name)||/[{}]/.test(p.value?.content??''))))return null;
    const pairs=n.props.filter(p=>!omit.includes(p.name)).map(p=>[p.name,p.value?.content??null]);
    if(new Set(pairs.map(p=>p[0])).size!==pairs.length)return null;
    return JSON.stringify(pairs.sort((a,b)=>a[0].localeCompare(b[0])));
  };
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script;
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return [];
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta);
    if(!safe(sr)||!safe(tr))return [];
    const originals=templateRegions(source,require,true),targets=templateRegions(code,require),queue=[[sr,tr]],seen=new Set(),plans=[];
    while(queue.length){const [s,d]=queue.shift();if(seen.has(d))continue;seen.add(d);
      if(['mixins','extends','setup','directives','render'].some(k=>one(s,k)||one(d,k)))continue;
      const registry=one(s,'components')?.value;if(!safe(registry))continue;
      const children=new Map();
      for(const p of registry.properties){const name=tag(key(p)),left=registered(sa,s,name,false),right=registered(ta,d,name,true);
        if(left&&right){children.set(name,[left.object,right.object]);queue.push([left.object,right.object]);}}
      const left=originals.filter(r=>r.owner?.start===s.start),right=targets.filter(r=>r.owner?.start===d.start);
      if(left.length!==1||right.length!==1)continue;
      const expected=rows(left[0].text),actual=rows(right[0].text);
      for(const row of actual){
        const sourceRows=expected.filter(r=>r.path===row.path);if(sourceRows.length!==1)continue;
        const before=sourceRows[0],u=before.node,v=row.node,sourceChildren=live(u),targetChildren=live(v);
        if(u.tag!==v.tag||!require('@vue/shared').isHTMLTag(u.tag)||sourceChildren.length!==1||targetChildren.length!==1
          ||sourceChildren[0].type!==1||targetChildren[0].type!==1)continue;
        const child=sourceChildren[0],target=targetChildren[0],pair=children.get(child.tag);
        if(!pair||child.tag!==target.tag||live(child).length||live(target).length)continue;
        if(['mixins','extends','setup','directives','render'].some(k=>one(pair[0],k)||one(pair[1],k)))continue;
        const sourceLoop=directives(child,'for'),sourceKey=bound(child,'key'),targetLoop=raw(v,'s-for'),targetKeys=raw(target,'key');
        if(sourceLoop.length!==1||sourceLoop[0].modifiers.length||sourceKey.length!==1
          ||targetLoop.length!==1||!targetLoop[0].value||targetKeys.length>1||raw(target,'s-for').length
          ||child.props.some(p=>p.type===7&&!['for','bind','on'].includes(p.name)
            ||p.type===7&&p.name==='bind'&&(!p.arg?.isStatic||p.modifiers.length))
          ||target.props.some(p=>p.type===6&&/^s-/.test(p.name)))continue;
        const sl=loop(sourceLoop[0].exp?.content),tl=loop(targetLoop[0].value.content),keyText=sourceKey[0].exp?.content;
        if(!sl||sl.track||!tl||!tl.track||JSON.stringify(sl.aliases)!==JSON.stringify(tl.aliases)
          ||sl.collection!==tl.collection||canon(keyText)!==canon(tl.track)
          ||!sl.aliases.some(name=>keyText===name||keyText.startsWith(name+'.')))continue;
        const prefix=staticAttrs(u),suffix=staticAttrs(v,['s-for']);if(prefix===null||prefix!==suffix)continue;
        if(one(one(pair[0],'props')?.value,'key')||one(one(pair[1],'dataTypes')?.value,'key'))continue;
        let proven=before.ancestors.length===row.ancestors.length;
        for(let i=0;proven&&i<before.ancestors.length;i++){
          const p=before.ancestors[i],q=row.ancestors[i];
          if(p.tag!==q.tag||signature(p,true)!==signature(q,false)
            ||p.props.some(p=>p.type===7&&(['html','text','slot','pre'].includes(p.name)||p.name==='bind'&&!p.arg)))proven=false;
        }
        if(!proven)continue;
        if(targetKeys.length){const p=targetKeys[0],value=p.value?.content,match=/^\s*(?:\{=([\s\S]+)=\}|\{\{([\s\S]+)\}\})\s*$/.exec(value??'');
          if(!match||canon(match[1]??match[2])!==canon(keyText))continue;}
        const base=right[0].offset;
        plans.push({start:base+targetLoop[0].loc.start.offset,end:base+targetLoop[0].loc.end.offset,replacement:'',rule:'source_registered_component_loop_child_v22'},
          {start:base+target.loc.start.offset+1+target.tag.length,end:base+target.loc.start.offset+1+target.tag.length,
            replacement:' '+targetLoop[0].loc.source,rule:'source_registered_component_loop_child_v22'});
        if(targetKeys.length)plans.push({start:base+targetKeys[0].loc.start.offset,end:base+targetKeys[0].loc.end.offset,
          replacement:'',rule:'source_loop_key_carried_by_native_trackby_v22'});
      }
    }
    return mapRegionPlans(plans,targets);
  }catch{return [];}
}
