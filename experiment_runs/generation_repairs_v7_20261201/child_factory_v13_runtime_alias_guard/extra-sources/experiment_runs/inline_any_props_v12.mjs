// Development proposal: an array-form Vue prop declaration has no type/default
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
            edits.push({start:y.loc.start.offset+removed.start,end:y.loc.start.offset+removed.end,replacement:'',rule:'staged_source_array_props_to_native_any_v12'});
            if(types)edits.push({start:y.loc.start.offset+types.value.start,end:y.loc.start.offset+types.value.end,
              replacement:'{'+body.join(',')+'}',rule:'staged_source_array_props_to_native_any_v12'});
            else edits.push({start:y.loc.start.offset+d.start+1,end:y.loc.start.offset+d.start+1,
              replacement:'dataTypes:{'+body.join(',')+'},',rule:'staged_source_array_props_to_native_any_v12'});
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
