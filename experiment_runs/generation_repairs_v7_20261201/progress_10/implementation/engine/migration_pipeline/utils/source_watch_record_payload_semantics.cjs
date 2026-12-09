// Read-only payload proof for source-internal ordinary JSON records. This is
// not a proof for external instance keys, accessors, proxies or custom coercion.
module.exports=function(require){
  const t=require('@babel/types'),traverse=require('@babel/traverse').default;
  const {one,safe}=require('./source_render_call_semantics.cjs');
  const {key}=require('./inline_identifier_recovery.cjs');
  const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object);
  const plain=k=>typeof k==='string'&&/^[A-Za-z][A-Za-z0-9_]*$/.test(k)
    &&!['__proto__','constructor','prototype'].includes(k);
  const scalar=n=>t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n);
  const json=n=>scalar(n)||t.isArrayExpression(n)&&n.elements.every(v=>v&&json(v))
    ||safe(n)&&n.properties.every(p=>t.isObjectProperty(p)&&plain(key(p))&&json(p.value));
  const math=new Set(['round','floor','ceil','trunc','abs','min','max','pow']);
  function prove(ast,root,rows,fields,setters,initial){
    // Dynamic payload exceptions must not alter the ordering of another
    // watcher in the same group. Multi-watch dynamic groups need separate proof.
    if(rows.length!==1)throw Error('record_watch_callback_group_order_unproven');
    const records=new Set(initial.properties.filter(p=>safe(p.value)&&json(p.value)).map(key));
    const props=one(root,'props')?.value;
    if(props&&!safe(props))throw Error('record_watch_props_unproven');
    for(const p of props?.properties??[]){
      const o=p.value,type=one(o,'type')?.value,def=one(o,'default')?.value;
      const value=t.isArrowFunctionExpression(def)&&!def.async&&!def.params.length&&!t.isBlockStatement(def.body)?def.body:def;
      if(safe(o)&&o.properties.every(v=>['type','default','required'].includes(key(v)))
        &&(!one(o,'required')||t.isBooleanLiteral(one(o,'required').value))
        &&t.isIdentifier(type,{name:'Object'})&&safe(value)&&json(value))records.add(key(p));
    }
    const watched=new Set(rows.map(r=>r.field)),reads=new Set([...fields,...records]);
    const nativeMember=(n,base,name)=>t.isMemberExpression(n)&&!n.computed
      &&t.isIdentifier(n.object,{name:base})&&(!name||t.isIdentifier(n.property,{name}));
    function value(n,path=null,seen=new Set()){
      if(scalar(n))return true;
      if(own(n))return watched.has(n.property.name);
      if(t.isMemberExpression(n)&&!n.computed&&own(n.object))return records.has(n.object.property.name)&&plain(n.property.name);
      if(t.isBinaryExpression(n)&&['+','-','*','/','%','**','===','!==','==','!=','<','>','<=','>='].includes(n.operator))return value(n.left)&&value(n.right);
      if(t.isUnaryExpression(n)&&['!','+','-','typeof'].includes(n.operator))return value(n.argument);
      if(t.isLogicalExpression(n))return value(n.left)&&value(n.right);
      if(t.isConditionalExpression(n))return value(n.test)&&value(n.consequent)&&value(n.alternate);
      if(path&&t.isCallExpression(n)&&!n.optional&&(t.isIdentifier(n.callee,{name:'Number'})
        ||nativeMember(n.callee,'Math')&&math.has(n.callee.property.name)))return true; // primitive result if evaluation completes
      if(t.isCallExpression(n)&&!n.optional&&nativeMember(n.callee,'Math')&&math.has(n.callee.property.name))return n.arguments.every(v=>value(v,path,seen));
      if(path&&t.isIdentifier(n)&&!seen.has(n.name)){
        const b=path.scope.getBinding(n.name);
        if(b?.constant&&['const','let'].includes(b.kind)&&t.isVariableDeclarator(b.path.node))
          return value(b.path.node.init,b.path,new Set([...seen,n.name]));
      }
      return false;
    }
    function literalRecord(n){return safe(n)&&n.properties.every(p=>t.isObjectProperty(p)&&plain(key(p))&&value(p.value));}
    const writeRecord=(n,path)=>t.isObjectExpression(n)&&n.properties.every(p=>t.isObjectProperty(p)
      &&(p.computed?t.isIdentifier(p.key):plain(key(p)))&&value(p.value,path));
    function allocation(n,path,seen=new Set()){
      if(literalRecord(n))return true;
      if(own(n))return records.has(n.property.name);
      if(t.isCallExpression(n)&&!n.optional&&nativeMember(n.callee,'Object','assign')
        &&t.isObjectExpression(n.arguments[0])&&!n.arguments[0].properties.length&&n.arguments.length>1)
        return n.arguments.slice(1).every(v=>(path?writeRecord(v,path):literalRecord(v))||own(v)&&records.has(v.property.name));
      if(t.isIdentifier(n)&&path&&!seen.has(n.name)){
        const binding=path.scope.getBinding(n.name);
        if(binding?.constant&&binding.kind==='const'&&t.isVariableDeclarator(binding.path.node))
          return allocation(binding.path.node.init,binding.path,new Set([...seen,n.name]));
      }
      return false;
    }
    const nativeNames=new Set(['Object','Math','Number','Promise']);
    function nativeUse(p){
      const parent=p.parentPath,n=parent.node,name=p.node.name;
      if(parent.isObjectProperty()&&!n.computed&&key(n)==='type'&&n.value===p.node&&['Object','Number'].includes(name))return;
      if(name==='Number'&&parent.isCallExpression()&&n.callee===p.node)return;
      if(parent.isMemberExpression()&&!n.computed&&n.object===p.node){
        const call=parent.parentPath;
        if(call.isCallExpression()&&call.node.callee===n&&(name==='Math'&&math.has(n.property.name)
          ||name==='Object'&&n.property.name==='assign'))return;
      }
      throw Error('record_watch_native_alias_or_use_unproven');
    }
    const methods=one(root,'methods')?.value;
    const emitters=new Set((methods?.properties??[]).filter(m=>{
      const s=m.body?.body,c=s?.length===1&&s[0].expression;
      return t.isObjectMethod(m)&&!m.async&&!m.generator&&m.params.length===2&&m.params.every(t.isIdentifier)
        &&t.isCallExpression(c)&&own(c.callee)&&c.callee.property.name==='$emit'&&c.arguments.length===2
        &&c.arguments.every((n,i)=>t.isIdentifier(n,{name:m.params[i].name}));
    }).map(key));
    function recordUse(path){
      const parent=path.parentPath,n=parent.node;
      if(parent.isMemberExpression()&&n.object===path.node&&!n.computed&&plain(n.property.name)){
        const next=parent.parentPath;
        if(next.isCallExpression()&&next.node.callee===n)throw Error('record_watch_record_method_unproven');
        if(next.isAssignmentExpression()&&next.node.left===n&&!value(next.node.right,next))throw Error('record_watch_record_value_unproven');
        return;
      }
      if(parent.isCallExpression()){
        const c=n.callee,index=n.arguments.indexOf(path.node);
        if(nativeMember(c,'Object','assign')&&index>0&&t.isObjectExpression(n.arguments[0])&&!n.arguments[0].properties.length)return;
        if(own(c)&&index===1&&(setters.has(c.property.name)&&t.isStringLiteral(n.arguments[0])&&records.has(n.arguments[0].value)
          ||emitters.has(c.property.name)))return;
      }
      throw Error('record_watch_record_escape_unproven');
    }
    traverse(ast,{
      ReferencedIdentifier(p){if(nativeNames.has(p.node.name)){
        if(p.scope.getBinding(p.node.name))throw Error('record_watch_native_shadowed');
        nativeUse(p);
      }},
      MemberExpression(p){
        if(!p.node.computed&&['__proto__','constructor','prototype'].includes(p.node.property.name))throw Error('record_watch_prototype_access_unproven');
        if(own(p.node)&&records.has(p.node.property.name)){
          if(p.parentPath.isAssignmentExpression()&&p.parent.left===p.node)return;
          recordUse(p);
        }
      },
      VariableDeclarator(p){
        if(!t.isIdentifier(p.node.id)||!allocation(p.node.init,p))return;
        const b=p.scope.getBinding(p.node.id.name);
        if(!b?.constant)throw Error('record_watch_record_alias_reassigned');
        for(const ref of b.referencePaths)recordUse(ref);
      },
      CallExpression(p){const n=p.node,c=n.callee;
        if(t.isMemberExpression(c)&&t.isIdentifier(c.object)&&['Object','Reflect'].includes(c.object.name)
          &&(!nativeMember(c,'Object','assign')||!t.isObjectExpression(n.arguments[0])||n.arguments[0].properties.length))
          throw Error('record_watch_reflection_or_shared_native_mutation');
        if(own(c)&&setters.has(c.property.name)&&t.isStringLiteral(n.arguments[0])&&records.has(n.arguments[0].value)){
          if(!fields.has(n.arguments[0].value)||!allocation(n.arguments[1],p))throw Error('record_watch_record_write_unproven');
        }
      },
      AssignmentExpression(p){mutation(p.node.left,p.node.right,p);},
      UpdateExpression(p){mutation(p.node.argument,null,p);},
      UnaryExpression(p){if(p.node.operator==='delete')mutation(p.node.argument,null,p);}
    });
    function mutation(left,right,path){
      let base=left;while(t.isMemberExpression(base)&&t.isMemberExpression(base.object))base=base.object;
      if(own(base)&&records.has(base.property.name)){
        if(left!==base||!fields.has(base.property.name)||!allocation(right,path))throw Error('record_watch_direct_record_mutation_unproven');
      }
    }
    const payload=n=>allocation(n,null);
    function lower(n){
      if(Array.isArray(n))return n.map(lower);if(!n||typeof n!=='object')return n;
      if(own(n)&&reads.has(n.property.name))return t.callExpression(t.memberExpression(
        t.memberExpression(t.thisExpression(),t.identifier('data')),t.identifier('get')),[t.stringLiteral(n.property.name)]);
      const result={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))result[k]=lower(v);
      return result;
    }
    return {payload,lower,reads,records,
      scope:{contract:'source_internal_ordinary_record_shallow_watch_payload_v1',
        input_domain:'ordinary_json_object_props_and_source_internal_record_writes',
        source_record_fields:[...records],single_dynamic_callback:true,
        arbitrary_external_calls_proven:false,accessors_proxies_custom_coercion_proven:false}};
  }
  return {prove};
};
