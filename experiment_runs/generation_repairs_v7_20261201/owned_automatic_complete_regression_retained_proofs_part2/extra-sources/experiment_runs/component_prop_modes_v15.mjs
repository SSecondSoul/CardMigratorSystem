// Staged source-bound direction repair on declared, registered component props.
// VNode keys, unknown attributes, .sync and component v-model stay untouched.
import {templateRegions,mapRegionPlans} from '../migration_system/browser/attribute-syntax.mjs'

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
            replacement:name+'='+quote+'{{ '+m[1].trim()+' }}'+quote,rule:'staged_source_registered_prop_one_way_v15'});
        }
      }
    }
    return mapRegionPlans(plans,target).sort((a,b)=>b.start-a.start);
  }catch{return [];}
}
