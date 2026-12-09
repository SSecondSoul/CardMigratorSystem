// Development-only proposal. Remove an extra generated native input callback
// only when a matching source v-model already has the exact San two-way binding.
import {templateRegions,mapRegionPlans} from '../migration_system/browser/attribute-syntax.mjs'

export function redundantModelHandlerEdits(source,code,require){
  const parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),shared=require('@vue/shared'),
    {one,safe,sourceParent,registered,declared,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const canon=n=>generate(clean(typeof n==='string'?parser.parseExpression(n):n),{compact:true,comments:false}).code;
  const own=(n,k)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&t.isIdentifier(n.property,{name:k});
  const plain=s=>typeof s==='string'&&/^[A-Za-z][A-Za-z0-9_]*$/.test(s)&&!['__proto__','constructor','prototype'].includes(s);
  function path(n){if(t.isIdentifier(n)&&plain(n.name))return [n.name];
    if(t.isMemberExpression(n)&&!n.optional){const p=path(n.object),v=n.computed?t.isStringLiteral(n.property)?n.property.value:null:n.property.name;
      if(p&&plain(v))return [...p,v];}return null;}
  function rows(region){const out=[];function visit(n,p,ancestors){let i=0;for(const c of n.children??[])if(c.type===1){
    const here=p+'/'+c.tag+'['+i+++']';out.push({node:c,path:here,ancestors});visit(c,here,[...ancestors,c]);}}
    visit(dom.parse(region.text),'',[]);return out;}
  function signature(node,target){return JSON.stringify(node.props.filter(p=>target?p.type===6&&/^s-(?:for|if|elif|else)$/.test(p.name):p.type===7&&['for','if','else-if','else'].includes(p.name))
    .map(p=>[target?p.name.replace(/^s-/,'').replace('elif','else-if'):p.name,(target?p.value?.content:p.exp?.content)?.replace(/\s+/g,' ').trim()??'']));}
  function functionOf(p){const f=t.isObjectMethod(p)?p:p?.value;return f&&(t.isObjectMethod(f)&&f.kind==='method'||t.isFunctionExpression(f)&&!f.id)
    &&!f.async&&!f.generator&&f.params.length===1&&t.isIdentifier(f.params[0])&&t.isBlockStatement(f.body)&&!f.body.directives?.length?f:null;}
  function handlerName(text){const n=parser.parseExpression(text);
    return t.isIdentifier(n)?n.name:t.isCallExpression(n)&&!n.optional&&t.isIdentifier(n.callee)&&n.arguments.length===1
      &&t.isIdentifier(n.arguments[0],{name:'$event'})?n.callee.name:null;}
  function writeMatches(fn,parts){
    const b=fn.body.body,c=b.length===1&&t.isExpressionStatement(b[0])&&b[0].expression;
    if(!t.isCallExpression(c)||c.optional||!t.isMemberExpression(c.callee)||c.callee.computed||!own(c.callee.object,'data')
      ||!t.isIdentifier(c.callee.property,{name:'set'})||c.arguments.length!==2||!t.isStringLiteral(c.arguments[0]))return false;
    const event=parser.parseExpression(fn.params[0].name+'.target.value'),value=c.arguments[1],field=c.arguments[0].value;
    if(field===parts.join('.')&&canon(value)===canon(event))return true;
    if(parts.length!==2||field!==parts[0]||!t.isObjectExpression(value)||value.properties.length!==2)return false;
    const [spread,p]=value.properties,n=spread?.argument;
    return t.isSpreadElement(spread)&&t.isCallExpression(n)&&!n.optional&&t.isMemberExpression(n.callee)&&!n.callee.computed
      &&own(n.callee.object,'data')&&t.isIdentifier(n.callee.property,{name:'get'})&&n.arguments.length===1
      &&t.isStringLiteral(n.arguments[0],{value:parts[0]})&&t.isObjectProperty(p)&&!p.computed&&key(p)===parts[1]&&canon(p.value)===canon(event);
  }
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script;
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return [];
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta);
    if(!safe(sr)||!safe(tr))return [];
    let scope;traverse(ta,{Program(p){scope=p.scope;p.stop();}});
    const san=scope.getBinding('san'),v=san?.path.node.init;
    if(scope.getBinding('module')||scope.getBinding('require')||!san?.constant||san.kind!=='const'||!t.isCallExpression(v)
      ||!t.isIdentifier(v.callee,{name:'require'})||v.arguments.length!==1||!t.isStringLiteral(v.arguments[0],{value:'san'}))return [];
    let unsafeRuntime=false;
    traverse(ta,{
      AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object;
        if(t.isIdentifier(n)&&['san','DataTypes'].includes(n.name))unsafeRuntime=true;},
      UpdateExpression(p){let n=p.node.argument;while(t.isMemberExpression(n))n=n.object;
        if(t.isIdentifier(n)&&['san','DataTypes'].includes(n.name))unsafeRuntime=true;},
      UnaryExpression(p){if(p.node.operator!=='delete')return;let n=p.node.argument;while(t.isMemberExpression(n))n=n.object;
        if(t.isIdentifier(n)&&['san','DataTypes'].includes(n.name))unsafeRuntime=true;},
      ReferencedIdentifier(p){
        if(p.node.name==='san'&&p.scope.getBinding('san')===san
          &&!(p.parentPath.isMemberExpression()&&p.parent.object===p.node&&!p.parent.computed))unsafeRuntime=true;
        if(p.node.name==='DataTypes'&&p.scope.getBinding('DataTypes')===scope.getBinding('DataTypes')
          &&!(p.parentPath.isMemberExpression()&&p.parent.object===p.node&&!p.parent.computed))unsafeRuntime=true;},
      MemberExpression(p){if(!t.isIdentifier(p.node.object,{name:'san'})||p.node.computed||p.node.property.name!=='DataTypes')return;
        if(p.parentPath.isMemberExpression()&&p.parent.object===p.node&&!p.parent.computed)return;
        if(p.parentPath.isVariableDeclarator()&&t.isIdentifier(p.parent.id,{name:'DataTypes'})&&p.parent.init===p.node)return;
        unsafeRuntime=true;},
      CallExpression(p){if(t.isIdentifier(p.node.callee,{name:'require'})&&p.node.arguments.length===1
        &&t.isStringLiteral(p.node.arguments[0],{value:'san'})&&p.node!==v)unsafeRuntime=true;}});
    const dataTypes=scope.getBinding('DataTypes'),typesValue=dataTypes?.path.node.init;
    if(dataTypes&&(!dataTypes.constant||dataTypes.kind!=='const'||!t.isMemberExpression(typesValue)||typesValue.computed
      ||!t.isIdentifier(typesValue.object,{name:'san'})||!t.isIdentifier(typesValue.property,{name:'DataTypes'})))unsafeRuntime=true;
    if(unsafeRuntime)return [];
    const owners=new Map(),queue=[[sr,tr]];
    while(queue.length){const [s,d]=queue.shift();if(owners.has(d.start))continue;owners.set(d.start,s.start);
      const registry=one(s,'components')?.value;if(!safe(registry))continue;
      for(const tag of new Set(registry.properties.map(p=>key(p).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()))){
        const a=registered(sa,s,tag,false),b=registered(ta,d,tag,true);if(a&&b)queue.push([a.object,b.object]);}
    }
    const originals=templateRegions(source,require,true),targets=templateRegions(code,require),plans=[],scriptEdits=[];
    for(const region of targets){
      const s=originals.filter(r=>r.owner?.start===owners.get(region.owner?.start));if(s.length!==1||!region.owner)continue;
      const src=s[0],sourceOwner=src.owner,targetOwner=region.owner;
      if(['mixins','extends','setup','render','directives'].some(k=>one(sourceOwner,k)||one(targetOwner,k)))continue;
      let sourceDomHook=false;
      function checkSource(n){if(!n||typeof n!=='object')return;if(Array.isArray(n)){n.forEach(checkSource);return;}
        if(t.isMemberExpression(n)&&!n.computed&&['addEventListener','dispatchEvent','$refs','$el'].includes(n.property.name))sourceDomHook=true;
        for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra'].includes(k))checkSource(v);}
      checkSource(sourceOwner);if(sourceDomHook)continue;
      const data=one(sourceOwner,'data'),returned=data?.body?.body?.length===1&&data.body.body[0];
      const fields=t.isReturnStatement(returned)&&safe(returned.argument)?new Set(returned.argument.properties.filter(t.isObjectProperty).map(key)):new Set();
      const known=declared(sourceOwner,true);for(const p of one(sourceOwner,'computed')?.value?.properties??[])known.add(key(p));
      for(const p of one(sourceOwner,'methods')?.value?.properties??[])known.add(key(p));
      const wrapper=one(targetOwner,'methods'),containers=[targetOwner,...(safe(wrapper?.value)?[wrapper.value]:[])],defs=new Map();
      for(const container of containers)for(const p of container.properties){const name=key(p),fn=functionOf(p);
        if(fn&&plain(name)&&!known.has(name)&&!['initData','inited','attached','disposed','watch','error'].includes(name)){
          if(defs.has(name))defs.set(name,null);else defs.set(name,{property:p,container,fn,uses:[],bad:false});}}
      const expected=rows(src),actual=rows(region);
      for(const row of actual)for(const p of row.node.props)if(p.type===6&&p.name.startsWith('on-')&&p.value){
        let name;try{name=handlerName(p.value.content);}catch{continue;}
        const def=defs.get(name);if(!def)continue;
        const matches=expected.filter(r=>r.path===row.path),left=matches.length===1&&matches[0],n=left?.node;
        let valid=!!n&&n.ns===0&&row.node.ns===0&&shared.isHTMLTag(n.tag)&&n.tag===row.node.tag
          &&['input','textarea','select'].includes(n.tag)&&left.ancestors.length===row.ancestors.length
          &&[...left.ancestors,n].every((node,i)=>{const other=[...row.ancestors,row.node][i];return node.tag===other.tag&&signature(node,false)===signature(other,true)});
        valid=valid&&[...left.ancestors,n].every(node=>!node.props.some(q=>q.type===7
          &&!['model','if','else-if','else','for','bind','on','show'].includes(q.name)));
        const model=n?.props.filter(q=>q.type===7&&q.name==='model');
        valid=valid&&model.length===1&&!model[0].modifiers.length&&!!model[0].exp
          &&!n.props.some(q=>q.type===7&&(q.name==='on'&&q.arg?.content===p.name.slice(3)||q.name==='bind'&&!q.arg));
        const type=n?.props.find(q=>q.type===6&&q.name==='type')?.value?.content??'text';
        valid=valid&&(n.tag!=='input'||['text','email','search','url','tel','password','date','time','datetime-local'].includes(type))
          &&!n?.props.some(q=>q.type===6&&q.name==='multiple')&&p.name===(n.tag==='select'?'on-change':'on-input');
        let parts,binding;
        if(valid)try{
          const expression=parser.parseExpression(model[0].exp.content);parts=path(expression);
          const values=row.node.props.filter(q=>q.type===6&&q.name==='value');
          binding=values.length===1&&/^\s*\{=([\s\S]+)=\}\s*$/.exec(values[0].value?.content??'');
          valid=!!parts&&fields.has(parts[0])&&!one(one(sourceOwner,'computed')?.value,parts[0])
            &&!!binding&&canon(binding[1])===canon(expression)&&writeMatches(def.fn,parts);
        }catch{valid=false;}
        if(!valid)def.bad=true;else def.uses.push(p);
      }
      const removed=new Map();
      for(const [name,def]of defs)if(def&&def.uses.length&&!def.bad){
        // Count every lexical template occurrence, not only the simple event
        // expressions recognized above. Compound calls, interpolation and
        // bindings must not retain a reference to a deleted method.
        const escaped=name.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
        if([...region.text.matchAll(new RegExp('(?<![\\w$])'+escaped+'(?![\\w$])','g'))].length!==def.uses.length)continue;
        let referenced=false;function walk(n){if(!n||typeof n!=='object')return;if(Array.isArray(n)){n.forEach(walk);return;}
          if((t.isMemberExpression(n)||t.isOptionalMemberExpression(n))&&t.isThisExpression(n.object)
            &&(n.computed||t.isIdentifier(n.property,{name})))referenced=true;
          for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra'].includes(k)){
            if(t.isThisExpression(v)&&!((t.isMemberExpression(n)||t.isOptionalMemberExpression(n))&&n.object===v))referenced=true;
            walk(v);}}
        walk(targetOwner);if(referenced)continue;
        const set=removed.get(def.container)??new Set();set.add(def.property);removed.set(def.container,set);
        for(const p of def.uses)plans.push({start:region.offset+p.loc.start.offset,end:region.offset+p.loc.end.offset,
          replacement:'',rule:'staged_source_v_model_redundant_handler_v12'});
      }
      for(const [container,set]of removed){const props=container.properties;
        if(container===wrapper?.value&&set.size===props.length){
          const index=targetOwner.properties.indexOf(wrapper),previous=targetOwner.properties[index-1],next=targetOwner.properties[index+1];
          let start=wrapper.start,end=wrapper.end;
          if(previous&&/^\s*,\s*$/.test(y.content.slice(previous.end,start)))start=previous.end;
          else if(next&&/^\s*,\s*$/.test(y.content.slice(end,next.start)))end=next.start;
          else if(targetOwner.properties.length!==1)throw Error('unproven_empty_wrapper_boundary');
          scriptEdits.push({start:y.loc.start.offset+start,end:y.loc.start.offset+end,replacement:'',rule:'staged_source_v_model_redundant_handler_v12'});
          continue;
        }
        for(let i=0;i<props.length;){if(!set.has(props[i])){i++;continue;}const first=i;while(i+1<props.length&&set.has(props[i+1]))i++;
          const last=i++;let start=props[first].start,end=props[last].end;
          if(first>0&&/^\s*,\s*$/.test(y.content.slice(props[first-1].end,start)))start=props[first-1].end;
          else if(last+1<props.length&&/^\s*,\s*$/.test(y.content.slice(end,props[last+1].start)))end=props[last+1].start;
          else if(set.size!==props.length)throw Error('unproven_callback_property_boundary');
          scriptEdits.push({start:y.loc.start.offset+start,end:y.loc.start.offset+end,replacement:'',rule:'staged_source_v_model_redundant_handler_v12'});
        }
      }
    }
    const edits=[...mapRegionPlans(plans,targets),...scriptEdits].sort((a,b)=>b.start-a.start);
    if(edits.some((e,i)=>i&&e.end>edits[i-1].start))return [];
    return edits;
  }catch{return [];}
}
