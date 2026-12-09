// Staged only: move an exact pure, source-owned prop factory out of native
// San initData (where the store/methods are not ready). No factory synthesis.
export function childFactoryBootstrapEdits(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    traverse=require('@babel/traverse').default,generate=require('@babel/generator').default,
    {one,safe,method,same,walk,sourceParent,registered}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const reserved=new Set(['__proto__','constructor','prototype','data','watch','fire','initData','inited','computed','components','template']);
  const plain=s=>typeof s==='string'&&/^[A-Za-z][A-Za-z0-9_]*$/.test(s)&&!reserved.has(s);
  const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&(!name||t.isIdentifier(n.property,{name}));
  const returned=m=>t.isObjectMethod(m)&&m.kind==='method'&&!m.async&&!m.generator&&!m.body.directives?.length
    &&m.body.body.length===1&&t.isReturnStatement(m.body.body[0])?m.body.body[0].argument:null;
  const literal=n=>t.isStringLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
    ||t.isNumericLiteral(n)&&Number.isFinite(n.value)
    ||t.isArrayExpression(n)&&n.elements.every(e=>e&&literal(e))
    ||safe(n)&&n.properties.every(p=>t.isObjectProperty(p)&&plain(key(p))&&literal(p.value));
  const print=n=>generate(n,{comments:false}).code;
  const record=n=>t.isObjectExpression(n)&&n.properties.filter(t.isSpreadElement).length<=1
    &&n.properties.every((p,i)=>t.isSpreadElement(p)?i===0:t.isObjectProperty(p)&&!p.computed&&plain(key(p)))
    &&new Set(n.properties.filter(t.isObjectProperty).map(key)).size===n.properties.filter(t.isObjectProperty).length;
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script;
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return [];
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),
      sr=sourceParent(sa),tr=parentOf(ta);
    if(!safe(sr)||!safe(tr))return [];
    let scope;traverse(ta,{Program(p){scope=p.scope;p.stop();}});
    const san=scope.getBinding('san'),init=san?.path.node.init;
    if(scope.getBinding('module')||scope.getBinding('require')||san?.kind!=='const'||!san.constant
      ||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})||init.arguments.length!==1
      ||!t.isStringLiteral(init.arguments[0],{value:'san'}))return [];
    // Refuse runtime patches and escapes; do not manufacture lifecycle order
    // under an unrecognized component constructor.
    let unsafe=false;
    for(const ref of san.referencePaths)if(!ref.parentPath.isMemberExpression()||ref.parent.object!==ref.node
      ||ref.parent.computed||!['defineComponent','DataTypes'].includes(ref.parent.property.name)
      ||ref.parent.property.name==='DataTypes'&&(!ref.parentPath.parentPath.isMemberExpression()
        ||ref.parentPath.parent.computed)&&!(ref.parentPath.parentPath.isVariableDeclarator()
          &&t.isIdentifier(ref.parentPath.parent.id,{name:'DataTypes'})))unsafe=true;
    const typesBinding=scope.getBinding('DataTypes');
    if(typesBinding){
      if(!typesBinding.constant||typesBinding.kind!=='const'
        ||!same(typesBinding.path.node.init,parser.parseExpression('san.DataTypes')))unsafe=true;
      for(const ref of typesBinding.referencePaths)if(!ref.parentPath.isMemberExpression()
        ||ref.parent.object!==ref.node||ref.parent.computed)unsafe=true;
    }
    walk(ta,n=>{if(t.isCallExpression(n)&&t.isIdentifier(n.callee,{name:'require'})&&n.arguments.length===1
        &&t.isStringLiteral(n.arguments[0],{value:'san'})&&n!==init)unsafe=true;
      if(t.isAssignmentExpression(n)||t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})){
      let root=n.left??n.argument;while(t.isMemberExpression(root))root=root.object;
      if(t.isIdentifier(root)&&['san','DataTypes'].includes(root.name))unsafe=true;}});
    if(unsafe)return [];
    const queue=[[sr,tr]],seen=new Set(),edits=[];
    while(queue.length){
      const [s,d]=queue.shift(),registry=one(s,'components')?.value;
      if(!safe(registry))continue;
      const tag=s=>s.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase();
      for(const name of new Set(registry.properties.map(p=>tag(key(p))))){
        const left=registered(sa,s,name,false),right=registered(ta,d,name,true);
        if(!left||!right||seen.has(right.object))continue;
        seen.add(right.object);queue.push([left.object,right.object]);
        const src=left.object,dst=right.object;
        const computed=one(dst,'computed');
        if(['mixins','extends','setup','computed','beforeCreate','created'].some(k=>one(src,k))
          ||['mixins','extends','construct','beforeInit'].some(k=>one(dst,k))
          ||computed&&(!t.isObjectProperty(computed)||!safe(computed.value)||computed.value.properties.length))continue;
        const data=method(src,'data'),original=returned(data),native=method(dst,'initData'),actual=returned(native),
          props=one(src,'props')?.value,types=one(dst,'dataTypes')?.value,hook=one(dst,'inited');
        const propNames=t.isArrayExpression(props)&&props.elements.every(t.isStringLiteral)?props.elements.map(n=>n.value):null;
        if(!safe(original)||original.properties.length!==1||data.params.length||!safe(actual)||native.params.length
          ||actual.properties.length!==1||!propNames||!propNames.every(plain)||!safe(types)
          ||hook&&(!t.isObjectMethod(hook)||hook.params.length||hook.async||hook.generator||hook.body.body.length))continue;
        const p=original.properties[0],q=actual.properties[0],call=p.value;
        if(!t.isObjectProperty(p)||!t.isObjectProperty(q)||!plain(key(p))||key(p)!==key(q)
          ||!t.isCallExpression(call)||call.optional||!own(call.callee)||!plain(call.callee.property.name)
          ||call.arguments.length!==1||!own(call.arguments[0])||!propNames.includes(call.arguments[0].property.name))continue;
        const factoryName=call.callee.property.name,prop=call.arguments[0].property.name,
          factory=method(one(src,'methods')?.value,factoryName),target=method(dst,factoryName),expr=returned(factory);
        if(!factory||factory.params.length!==1||!t.isIdentifier(factory.params[0])||!plain(factory.params[0].name)
          ||!target||!same(factory,target)||!t.isConditionalExpression(expr)
          ||!t.isIdentifier(expr.test,{name:factory.params[0].name})||!literal(expr.alternate)||!safe(expr.alternate)
          ||!record(expr.consequent)||!same(one(types,prop)?.value,parser.parseExpression('san.DataTypes.any'))
          ||propNames.includes(key(p))||propNames.includes(factoryName))continue;
        const arg=factory.params[0].name;
        const path=n=>t.isIdentifier(n,{name:arg})||t.isMemberExpression(n)&&!n.computed&&plain(n.property.name)&&path(n.object);
        const value=n=>literal(n)||path(n)||t.isLogicalExpression(n)&&['||','&&','??'].includes(n.operator)&&value(n.left)&&value(n.right)
          ||t.isArrayExpression(n)&&n.elements.every(e=>e&&(t.isSpreadElement(e)?value(e.argument):value(e)))
          ||record(n)&&n.properties.every(p=>t.isSpreadElement(p)?path(p.argument):value(p.value));
        if(!value(expr.consequent))continue;
        const read=t.callExpression(parser.parseExpression('this.data.get'),[t.stringLiteral(prop)]),
          expected=t.callExpression(t.memberExpression(t.thisExpression(),t.identifier(factoryName)),[read]);
        if(!same(q.value,expected))continue;
        const statement=t.expressionStatement(t.callExpression(parser.parseExpression('this.data.set'),[
          t.stringLiteral(key(p)),expected]));
        const restored=t.objectMethod('method',t.identifier('inited'),[],t.blockStatement([statement]));
        const offset=y.loc.start.offset;
        edits.push({start:offset+q.value.start,end:offset+q.value.end,replacement:print(expr.alternate),rule:'staged_source_child_factory_bootstrap_v13'});
        edits.push(hook?{start:offset+hook.start,end:offset+hook.end,replacement:print(restored),rule:'staged_source_child_factory_bootstrap_v13'}
          :{start:offset+dst.start+1,end:offset+dst.start+1,replacement:print(restored)+',',rule:'staged_source_child_factory_bootstrap_v13'});
      }
    }
    edits.sort((a,b)=>b.start-a.start);
    return edits.some((e,i)=>i&&e.end>edits[i-1].start)?[]:edits;
  }catch{return [];}
}
