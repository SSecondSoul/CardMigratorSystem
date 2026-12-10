// Source-bound correction: an array-form Vue prop declaration has no type/default
// coercion. Preserve it as native San any metadata, not an ignored props option.
export function inlineAnyPropEdits(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    traverse=require('@babel/traverse').default,{one,safe,sourceParent,registered}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs'),edits=[];
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script;
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return edits;
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),
      sr=sourceParent(sa),tr=parentOf(ta);
    if(!safe(sr)||!safe(tr))return edits;
    let scope;traverse(ta,{Program(p){scope=p.scope;p.stop();}});
    const san=scope.getBinding('san'),init=san?.path.node.init;
    if(scope.getBinding('module')||scope.getBinding('require')||!san?.constant||san.kind!=='const'
      ||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})||init.arguments.length!==1
      ||!t.isStringLiteral(init.arguments[0],{value:'san'}))return edits;
    let unsafe=false;
    traverse(ta,{AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object;
      if(t.isIdentifier(n)&&['san','DataTypes'].includes(n.name))unsafe=true;},
      UpdateExpression(p){let n=p.node.argument;while(t.isMemberExpression(n))n=n.object;
        if(t.isIdentifier(n)&&['san','DataTypes'].includes(n.name))unsafe=true;},
      UnaryExpression(p){if(p.node.operator!=='delete')return;let n=p.node.argument;while(t.isMemberExpression(n))n=n.object;
        if(t.isIdentifier(n)&&['san','DataTypes'].includes(n.name))unsafe=true;},
      MemberExpression(p){if(t.isThisExpression(p.node.object)&&!p.node.computed&&p.node.property.name==='props')unsafe=true;
        if(t.isIdentifier(p.node.object,{name:'san'})&&!p.node.computed&&p.node.property.name==='DataTypes'){
          const parent=p.parentPath;
          if(parent.isMemberExpression()&&parent.node.object===p.node&&!parent.node.computed)return;
          if(parent.isVariableDeclarator()&&t.isIdentifier(parent.node.id,{name:'DataTypes'})&&parent.node.init===p.node)return;
          unsafe=true;
        }},
      ReferencedIdentifier(p){
        if(p.node.name==='san'&&p.scope.getBinding('san')===san
          &&!(p.parentPath.isMemberExpression()&&p.parent.object===p.node&&!p.parent.computed))unsafe=true;
        if(p.node.name==='DataTypes'&&p.scope.getBinding('DataTypes')===scope.getBinding('DataTypes')
          &&!(p.parentPath.isMemberExpression()&&p.parent.object===p.node&&!p.parent.computed))unsafe=true;
      },CallExpression(p){if(t.isIdentifier(p.node.callee,{name:'require'})&&p.node.arguments.length===1
        &&t.isStringLiteral(p.node.arguments[0],{value:'san'})&&p.node!==init)unsafe=true;}});
    if(unsafe)return edits;
    const names=n=>t.isArrayExpression(n)&&n.elements.every(v=>t.isStringLiteral(v)&&/^[A-Za-z][A-Za-z0-9_]*$/.test(v.value)
      &&!['__proto__','constructor','prototype'].includes(v.value))?n.elements.map(v=>v.value):null;
    const nativeType=n=>{
      if(t.isMemberExpression(n)&&!n.computed&&t.isIdentifier(n.object,{name:'DataTypes'})){
        const binding=scope.getBinding('DataTypes'),v=binding?.path.node.init;
        return !!binding?.constant&&binding.kind==='const'&&t.isMemberExpression(v)&&!v.computed
          &&t.isIdentifier(v.object,{name:'san'})&&t.isIdentifier(v.property,{name:'DataTypes'});
      }
      return t.isMemberExpression(n)&&!n.computed&&t.isMemberExpression(n.object)&&!n.object.computed
        &&t.isIdentifier(n.object.object,{name:'san'})&&t.isIdentifier(n.object.property,{name:'DataTypes'});
    };
    function removeProperty(object,p){
      const i=object.properties.indexOf(p),previous=object.properties[i-1],next=object.properties[i+1];
      if(previous&&/^\s*,\s*$/.test(y.content.slice(previous.end,p.start)))return {start:previous.end,end:p.end};
      if(next&&/^\s*,\s*$/.test(y.content.slice(p.end,next.start)))return {start:p.start,end:next.start};
      if(object.properties.length===1)return {start:p.start,end:p.end};
      return null;
    }
    const queue=[[sr,tr]],seen=new Set();
    while(queue.length){const [s,d]=queue.shift();if(seen.has(d))continue;seen.add(d);
      if(!['mixins','extends','setup'].some(k=>one(s,k)||one(d,k))){
        const original=one(s,'props'),target=one(d,'props'),left=names(original?.value),right=names(target?.value),types=one(d,'dataTypes');
        if(left&&right&&new Set(left).size===left.length&&left.length===right.length
          &&[...left].sort().join('\0')===[...right].sort().join('\0')
          &&t.isObjectProperty(target)&&(!types||t.isObjectProperty(types)&&safe(types.value))){
          const removed=removeProperty(d,target),existing=types?.value.properties??[];
          if(removed&&existing.every(p=>t.isObjectProperty(p)&&(!left.includes(key(p))||nativeType(p.value)))){
            const added=left.filter(name=>!one(types?.value,name));
            const body=existing.map(p=>left.includes(key(p))?JSON.stringify(key(p))+':san.DataTypes.any':y.content.slice(p.start,p.end));
            body.push(...added.map(name=>JSON.stringify(name)+':san.DataTypes.any'));
            edits.push({start:y.loc.start.offset+removed.start,end:y.loc.start.offset+removed.end,replacement:'',rule:'source_array_props_to_native_any_v13'});
            if(types)edits.push({start:y.loc.start.offset+types.value.start,end:y.loc.start.offset+types.value.end,
              replacement:'{'+body.join(',')+'}',rule:'source_array_props_to_native_any_v13'});
            else edits.push({start:y.loc.start.offset+d.start+1,end:y.loc.start.offset+d.start+1,
              replacement:'dataTypes:{'+body.join(',')+'},',rule:'source_array_props_to_native_any_v13'});
          }
        }
      }
      const registry=one(s,'components')?.value;if(!safe(registry))continue;
      for(const tag of new Set(registry.properties.map(p=>key(p).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()))){
        const a=registered(sa,s,tag,false),b=registered(ta,d,tag,true);if(a&&b)queue.push([a.object,b.object]);
      }
    }
    edits.sort((a,b)=>b.start-a.start);
    if(edits.some((e,i)=>i&&e.end>edits[i-1].start))return [];
    return edits;
  }catch{return [];}
}

// Source-bound direction repair on declared, registered component props.
// VNode keys, unknown attributes, .sync and component v-model stay untouched.
import {templateRegions,mapRegionPlans} from './attribute-syntax.mjs'

export function componentPropModeEdits(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    traverse=require('@babel/traverse').default,generate=require('@babel/generator').default,dom=require('@vue/compiler-dom'),
    {one,safe,declared,clean,sourceParent,registered,walk}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const plain=s=>typeof s==='string'&&/^[A-Za-z][A-Za-z0-9_]*$/.test(s)&&!['__proto__','prototype','constructor'].includes(s);
  const canon=s=>generate(clean(parser.parseExpression(s)),{compact:true,comments:false}).code;
  function rows(region){const out=[];function visit(n,path,ancestors){let i=0;for(const c of n.children??[])if(c.type===1){
    const here=path+'/'+c.tag+'['+i+++']';out.push({node:c,path:here,ancestors});visit(c,here,[...ancestors,c]);}}
    visit(dom.parse(region.text),'',[]);return out;}
  function signature(n,source){return JSON.stringify(n.props.filter(p=>source?p.type===7&&['for','if','else-if','else'].includes(p.name)
    :p.type===6&&/^s-(?:for|if|elif|else)$/.test(p.name)).map(p=>{
      const name=source?p.name:p.name.slice(2).replace('elif','else-if');let text=(source?p.exp?.content:p.value?.content)??'';
      if(name==='for')text=text.replace(/^\s*\(([^()]*)\)\s+in\s+/,'$1 in ').replace(/\s+trackby\s+.*$/,'').replace(/\s+/g,'');
      else if(text)text=canon(text);return [name,text];}));}
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script;
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return [];
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta);
    if(!safe(sr)||!safe(tr))return [];
    let scope;traverse(ta,{Program(p){scope=p.scope;p.stop();}});
    const san=scope.getBinding('san'),native=san?.path.node.init;
    if(scope.getBinding('module')||scope.getBinding('require')||san?.kind!=='const'||!san.constant
      ||!t.isCallExpression(native)||!t.isIdentifier(native.callee,{name:'require'})||native.arguments.length!==1
      ||!t.isStringLiteral(native.arguments[0],{value:'san'}))return [];
    let unsafe=false;
    for(const ref of san.referencePaths){if(!ref.parentPath.isMemberExpression()||ref.parent.object!==ref.node||ref.parent.computed)unsafe=true;
      if(ref.parent.property?.name==='DataTypes'){const p=ref.parentPath.parentPath;
        if(!(p.isMemberExpression()&&!p.node.computed)&&!(p.isVariableDeclarator()&&t.isIdentifier(p.node.id,{name:'DataTypes'})))unsafe=true;}}
    const dt=scope.getBinding('DataTypes');
    if(dt){if(dt.kind!=='const'||!dt.constant||canon(generate(dt.path.node.init).code)!=='san.DataTypes')unsafe=true;
      for(const r of dt.referencePaths)if(!r.parentPath.isMemberExpression()||r.parent.object!==r.node||r.parent.computed)unsafe=true;}
    walk(ta,n=>{if(t.isAssignmentExpression(n)||t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})){
      let root=n.left??n.argument;while(t.isMemberExpression(root))root=root.object;
      if(t.isIdentifier(root)&&['san','DataTypes'].includes(root.name))unsafe=true;}
      if(t.isCallExpression(n)&&t.isIdentifier(n.callee,{name:'require'})&&n.arguments.length===1
        &&t.isStringLiteral(n.arguments[0],{value:'san'})&&n!==native)unsafe=true;});
    if(unsafe)return [];
    const original=templateRegions(source,require,true),target=templateRegions(code,require),queue=[[sr,tr]],seen=new Set(),plans=[];
    while(queue.length){const [s,d]=queue.shift();if(seen.has(d))continue;seen.add(d);
      if(['mixins','extends','setup','render','directives'].some(k=>one(s,k)||one(d,k)))continue;
      const registry=one(s,'components')?.value;if(!safe(registry))continue;
      const children=new Map();
      for(const p of registry.properties){const tag=key(p).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),
        a=registered(sa,s,tag,false),b=registered(ta,d,tag,true);
        if(a&&b){queue.push([a.object,b.object]);if(!['mixins','extends','setup'].some(k=>one(a.object,k)||one(b.object,k)))children.set(tag,[a.object,b.object]);}}
      const left=original.filter(r=>r.owner?.start===s.start),right=target.filter(r=>r.owner?.start===d.start);
      if(left.length!==1||right.length!==1)continue;
      const sourceRows=rows(left[0]),targetRows=rows(right[0]);
      const state=declared(s,true);for(const p of one(s,'computed')?.value?.properties??[])state.add(key(p));
      for(const row of targetRows){const pair=children.get(row.node.tag);if(!pair)continue;
        const matches=sourceRows.filter(r=>r.path===row.path);if(matches.length!==1)continue;
        const expected=matches[0],nodes=[...expected.ancestors,expected.node],peers=[...row.ancestors,row.node];
        if(nodes.length!==peers.length||nodes.some((n,i)=>n.tag!==peers[i].tag||signature(n,true)!==signature(peers[i],false)))continue;
        if(nodes.some(n=>n.props.some(p=>p.type===7&&(!['bind','on','if','else-if','else','for','show'].includes(p.name)
          ||p.name==='bind'&&!p.arg))))continue;
        const props=declared(pair[0],true),nativeProps=declared(pair[1],false),names=new Set(state);
        for(const n of nodes){const loop=n.props.find(p=>p.type===7&&p.name==='for')?.exp?.content;
          if(loop){const match=/^\s*\(?\s*([A-Za-z][\w]*)\s*(?:,\s*([A-Za-z][\w]*))?\s*\)?\s+in\s+/.exec(loop);
            if(!match){names.clear();break;}names.add(match[1]);if(match[2])names.add(match[2]);}}
        const pure=n=>t.isIdentifier(n)&&names.has(n.name)||t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
          ||t.isMemberExpression(n)&&!n.optional&&!n.computed&&plain(n.property.name)&&pure(n.object)
          ||t.isUnaryExpression(n)&&['!','+','-'].includes(n.operator)&&pure(n.argument)
          ||(t.isBinaryExpression(n)||t.isLogicalExpression(n))&&pure(n.left)&&pure(n.right)
          ||t.isConditionalExpression(n)&&pure(n.test)&&pure(n.consequent)&&pure(n.alternate);
        for(const p of expected.node.props){
          if(p.type!==7||p.name!=='bind'||!p.arg?.isStatic||p.modifiers.length||!p.exp)continue;
          const name=p.arg.content;if(!plain(name)||['key','ref','is'].includes(name)||!props.has(name)||!nativeProps.has(name))continue;
          const actual=row.node.props.filter(q=>q.type===6&&q.name===name);if(actual.length!==1||!actual[0].value)continue;
          const v=actual[0],m=/^\s*\{=([\s\S]+)=\}\s*$/.exec(v.value.content),quote=v.value.loc.source[0];
          if(!m||!['"',"'"].includes(quote))continue;
          if(!pure(parser.parseExpression(p.exp.content))||canon(p.exp.content)!==canon(m[1]))continue;
          plans.push({start:right[0].offset+v.loc.start.offset,end:right[0].offset+v.loc.end.offset,
            replacement:name+'='+quote+'{{ '+m[1].trim()+' }}'+quote,rule:'source_registered_prop_one_way_v15'});
        }
      }
    }
    return mapRegionPlans(plans,target).sort((a,b)=>b.start-a.start);
  }catch{return [];}
}
