// Move one existing native void element among source-matched
// text/interpolation siblings. No full-template generation or runtime hook.

export function sourceVoidSiblingEdits(source,code,require,{templateRegions,mapRegionPlans}){
  const compiler=require('@vue/compiler-dom'),shared=require('@vue/shared'),babel=require('@babel/parser'),
    t=require('@babel/types'),generate=require('@babel/generator').default,
    {declared,one}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {pureClassRead}=require('./migration_pipeline/utils/class_binding_semantics.cjs'),plans=[];
  const key=p=>!p.computed&&(p.key?.name??p.key?.value);
  const canon=text=>generate(babel.parseExpression(text),{compact:true,comments:false}).code;
  function records(region){const result=[];
    function walk(parent,path,ancestors){let i=0;for(const node of parent.children??[])if(node.type===1){
      const here=path+'/'+node.tag+'['+i+++']';result.push({node,path:here,ancestors});walk(node,here,[...ancestors,node]);}}
    walk(compiler.parse(region.text),'',[]);return result;}
  function native(region,node){
    return !!region.owner&&node.ns===0&&shared.isHTMLTag(node.tag)&&!['mixins','extends','setup'].some(n=>one(region.owner,n))
      &&!(one(region.owner,'components')?.value?.properties??[]).some(p=>String(key(p)).toLowerCase()===node.tag.toLowerCase());
  }
  function signature(n,target){const result=[];
    for(const p of n.props){
      const name=target?(p.type===6&&p.name.startsWith('s-')?p.name.slice(2):null):p.type===7?p.name:null;
      if(!['for','if','else','else-if','elif'].includes(name))continue;
      if(name==='else'){result.push('else');continue;}
      const raw=target?p.value?.content:p.exp?.content;
      if(name==='for'){
        const m=/^\s*\(?\s*([\w$]+)(?:\s*,\s*([\w$]+))?\s*\)?\s+in\s+([\s\S]+?)(?:\s+trackby\s+([\s\S]+))?\s*$/.exec(raw??'');
        const keys=target?[]:n.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.content==='key');
        if(!m||keys.length>1)throw Error('unknown_loop');
        result.push(['for',m[1],m[2]??'',canon(m[3]),canon((target?m[4]:keys[0]?.exp?.content)??'undefined')]);
      }else result.push([name==='elif'?'else-if':name,canon(/^\s*{{([\s\S]+)}}\s*$/.exec(raw??'')?.[1]??raw)]);
    }
    return JSON.stringify(result);
  }
  function attributes(n,target){const result=[],seen=new Set();
    for(const p of n.props){let name,value;
      if(!target&&p.type===7){
        if(!p.arg?.isStatic||!p.exp||p.modifiers.length||!['bind','on'].includes(p.name))return null;
        name=(p.name==='on'?'event:':'bound:')+p.arg.content;value=canon(p.exp.content);
      }else if(p.type===6){
        if(/^(s-|v-|@|:)/.test(p.name))return null;
        // A matching reflected VALUE alias is a separately source-owned
        // native serialization fix. Keep its bytes on the moved input rather
        // than making the topology rule conflict with that existing fix.
        if(target&&n.tag==='input'&&p.name==='VALUE'){
          const value=n.props.filter(q=>q.type===6&&q.name==='value');
          const a=/^\s*{{([\s\S]+)}}\s*$/.exec(p.value?.content??''),
            b=value.length===1&&/^\s*{{([\s\S]+)}}\s*$/.exec(value[0].value?.content??'');
          if(a&&b&&canon(a[1])===canon(b[1]))continue;
        }
        const expression=target&&/^\s*{{([\s\S]+)}}\s*$/.exec(p.value?.content??'');
        name=p.name.startsWith('on-')?'event:'+p.name.slice(3):expression?'bound:'+p.name:'literal:'+p.name;
        value=p.name.startsWith('on-')?canon(p.value?.content??''):expression?canon(expression[1]):p.value?.content??null;
      }else return null;
      if(seen.has(name))return null;seen.add(name);result.push([name,value]);
    }
    return JSON.stringify(result.sort((a,b)=>a[0].localeCompare(b[0])));
  }
  function stream(children,names){const parts=[];
    for(const n of children){
      if(n.type===1)continue;
      if(n.type===2){const value=n.content.replace(/\s+/g,' ').trim();if(value)parts.push(['text',value]);}
      else if(n.type===5){const ast=babel.parseExpression(n.content.content);if(!pureClassRead(ast,names))return null;
        parts.push(['expression',canon(n.content.content)]);}
      else return null;
    }
    return JSON.stringify(parts);
  }
  const original=[];
  for(const region of templateRegions(source,require,true))try{original.push({region,rows:records(region)});}
    catch{/* This region has no source topology proof. Other repairs still run. */}
  const targets=templateRegions(code,require);
  for(const region of targets){const matches=original.filter(r=>r.region.scope===region.scope);if(matches.length!==1)continue;
    const sourceRegion=matches[0].region,expected=matches[0].rows;let actual;
    try{actual=records(region);}catch{continue;}
    for(const row of actual)try{
      const found=expected.filter(r=>r.path===row.path&&r.node.tag===row.node.tag);if(found.length!==1)continue;
      const src=found[0],left=src.node.children??[],right=row.node.children??[],a=left.filter(c=>c.type===1);
      let b=right.filter(c=>c.type===1),wrapper=null,flatRight=right;
      if(b.length===2){
        const wrappers=b.filter(n=>n.tag==='span'&&!n.props.length&&n.children.length
          &&n.children.every(c=>c.type===2||c.type===5)&&native(region,n)),voids=b.filter(n=>shared.isVoidTag(n.tag));
        if(wrappers.length===1&&voids.length===1){wrapper=wrappers[0];b=voids;
          flatRight=right.flatMap(n=>n===wrapper?n.children:[n]);}
      }
      if(a.length!==1||b.length!==1||a[0].tag!==b[0].tag||!shared.isVoidTag(a[0].tag)
        ||[src.node,a[0],...src.ancestors].some(n=>!native(sourceRegion,n))
        ||[row.node,b[0],...row.ancestors].some(n=>!native(region,n)))continue;
      const lc=[...src.ancestors,src.node],rc=[...row.ancestors,row.node];
      if(lc.length!==rc.length||lc.some((n,i)=>n.tag!==rc[i].tag||signature(n,false)!==signature(rc[i],true)
        ||n.props.some(p=>p.type===7&&(['html','text','pre','slot'].includes(p.name)||p.name==='bind'&&!p.arg))))continue;
      if(signature(a[0],false)!=='[]'||signature(b[0],true)!=='[]'||attributes(a[0],false)!==attributes(b[0],true)
        ||attributes(a[0],false)===null)continue;
      const names=declared(sourceRegion.owner,true);
      for(const n of lc)for(const p of n.props)if(p.type===7&&p.name==='for'){
        const m=/^\s*\(?\s*([\w$]+)(?:\s*,\s*([\w$]+))?\s*\)?\s+in\b/.exec(p.exp?.content??'');
        if(m)for(const name of m.slice(1).filter(Boolean))names.add(name);}
      const wanted=stream(left,names),observed=stream(flatRight,names);
      if(wanted===null||wanted!==observed)continue;
      const before=(children,child)=>stream(children.slice(0,children.indexOf(child)),names);
      if(!wrapper&&before(left,a[0])===before(flatRight,b[0]))continue;
      const text=left.map(n=>n===a[0]?b[0].loc.source:n.loc.source).join('');
      plans.push({start:region.offset+right[0].loc.start.offset,end:region.offset+right.at(-1).loc.end.offset,
        replacement:text,rule:wrapper?'source_owned_void_text_unwrap_and_order_v10':'source_owned_void_text_sibling_order_v9'});
    }catch{/* Unknown ownership, payload, text or scopes is not a permutation proof. */}
  }
  return mapRegionPlans(plans,targets);
}
