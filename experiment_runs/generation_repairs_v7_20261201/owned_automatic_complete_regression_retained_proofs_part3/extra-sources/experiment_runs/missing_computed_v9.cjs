// Development-only missing-getter repair. No component names or template/data
// generation. Existing conflicting definitions are never replaced here.
module.exports=function(require){
  const parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc'),
    {one,safe,sourceParent,declared,walk}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {key,parentOf}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const globals=new Set(['Date','Object','Array','Math','String','Number','Boolean','JSON','undefined','NaN','Infinity']);
  const nativeQueries=new Set(['filter','map','find','findIndex','some','every','reduce','reduceRight','slice','concat',
    'includes','indexOf','lastIndexOf','join','toLowerCase','toUpperCase','trim','trimStart','trimEnd','localeCompare',
    'getTime','getDate','getFullYear','getMonth','getDay','toISOString','toLocaleDateString','toLocaleTimeString']);
  const math=new Set(['abs','min','max','round','floor','ceil','pow','sqrt']);
  const denied=new Set(['__proto__','prototype','constructor','data','watch','fire','ref','initData','inited','attached','disposed']);
  const ordinary=name=>typeof name==='string'&&/^[A-Za-z][\w$]*$/.test(name)&&!denied.has(name);
  const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&t.isIdentifier(n.property);
  const callable=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.async&&!n.generator&&!n.body.directives?.length
    &&n.params.every(p=>t.isIdentifier(p))&&new Set(n.params.map(p=>p.name)).size===n.params.length;
  const returned=(o,name)=>{const fn=one(o,name);return callable(fn)&&!fn.params.length&&fn.body.body.length===1
    &&t.isReturnStatement(fn.body.body[0])&&safe(fn.body.body[0].argument)?fn.body.body[0].argument:null;};
  function run(source,code,repair=false){
    const result={code,changes:[],proofs:[],reviews:[],findings:[],production_admission:false};
    try{
      const left=parse(source),right=parse(code);
      if(left.errors.length||right.errors.length||!left.descriptor.script||!right.descriptor.script
        ||left.descriptor.scriptSetup||right.descriptor.scriptSetup)return result;
      const a=parser.parse(left.descriptor.script.content,{sourceType:'unambiguous'}),b=parser.parse(right.descriptor.script.content,{sourceType:'unambiguous'}),
        src=sourceParent(a),dst=parentOf(b),computed=one(src,'computed')?.value,targetComputed=one(dst,'computed')?.value,
        methods=one(src,'methods')?.value??t.objectExpression([]),data=returned(src,'data'),initial=returned(dst,'initData');
      if(!safe(src)||!safe(dst)||!safe(computed)||!safe(methods)||!data||!initial
        ||targetComputed&&!safe(targetComputed)||[src,dst].some(o=>one(o,'mixins')||one(o,'extends')))return result;
      let sourceScope,targetScope,unsafe=false;
      for(const [ast,side]of [[a,'source'],[b,'target']])traverse(ast,{Program(p){
        if(side==='source')sourceScope=p.scope;else targetScope=p.scope;
        if([...globals].some(n=>p.scope.getBinding(n)))unsafe=true;
      },AssignmentExpression(p){nativeWrite(p.node.left)},UpdateExpression(p){nativeWrite(p.node.argument)},
      UnaryExpression(p){if(p.node.operator==='delete')nativeWrite(p.node.argument)}});
      function nativeWrite(n){
        if(t.isMemberExpression(n)&&nativeQueries.has(n.computed?n.property.value:n.property.name))unsafe=true;
        while(t.isMemberExpression(n))n=n.object;
        if(t.isIdentifier(n)&&[...globals,'san','globalThis','window'].includes(n.name))unsafe=true;
      }
      traverse(t.file(t.program([t.expressionStatement(t.cloneNode(src??t.objectExpression([]),true))])),{
        ObjectMethod(p){if(['get','set'].includes(p.node.kind)||['toString','valueOf'].includes(key(p.node)))unsafe=true;},
        NewExpression(p){if(t.isIdentifier(p.node.callee,{name:'Proxy'}))unsafe=true;},
        MemberExpression(p){if(['defineProperty','defineProperties','setPrototypeOf','__defineGetter__','__defineSetter__']
          .includes(p.node.computed?p.node.property.value:p.node.property.name))unsafe=true;}
      });
      traverse(a,{ObjectMethod(p){if(p.node.start<src.start||p.node.end>src.end)return;
        if(nativeQueries.has(key(p.node))&&p.parent!==methods&&p.parent!==computed)unsafe=true;},
        ObjectProperty(p){if(p.node.start>=src.start&&p.node.end<=src.end&&nativeQueries.has(key(p.node))&&t.isFunction(p.node.value))unsafe=true;}
      });
      const runtime=targetScope.getBinding('san'),init=runtime?.path.node.init;
      if(unsafe||sourceScope.getBinding('module')||targetScope.getBinding('module')||targetScope.getBinding('require')
        ||!runtime?.constant||runtime.kind!=='const'||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})
        ||init.arguments.length!==1||!t.isStringLiteral(init.arguments[0],{value:'san'}))return result;
      const fields=declared(src,true),computedNames=new Set(computed.properties.map(key)),sourceUsed=new Set();
      walk(a,n=>{if(t.isIdentifier(n))sourceUsed.add(n.name)});
      const clean=n=>Array.isArray(n)?n.map(clean):n&&typeof n==='object'?Object.fromEntries(Object.entries(n)
        .filter(([k])=>!['loc','start','end','extra','leadingComments','trailingComments','innerComments'].includes(k)).map(([k,v])=>[k,clean(v)])):n;
      const canonical=n=>generate(clean(n),{compact:true,comments:false}).code;
      const proposals=[];
      for(const getter of computed.properties){
        const name=key(getter),existing=one(targetComputed,name),used=new Set(sourceUsed);
        // Helper bindings live inside this NEW source-derived getter only.
        // Target-only identifiers in other scopes cannot capture them; making
        // their names depend on unrelated target methods would lose a valid
        // source-body proof after an otherwise harmless repair.
        if(!ordinary(name)||!callable(getter)||getter.params.length||existing&&!callable(existing)
          ||one(dst,name)||one(initial,name)||one(data,name)||one(one(src,'props')?.value,name)||one(methods,name))continue;
        try{
          const helperNames=new Map(),verified=new Set(),active=new Set(),reads=new Set(),arrayRoots=new Set();
          function getterPath(fn){let found;traverse(a,{ObjectMethod(p){if(p.node===fn){found=p;p.stop();}}});
            if(!found)throw Error('source_function_owner_unproven');return found;}
          function arrayRoot(n){
            if(!own(n))return;
            const field=n.property.name,source=one(data,field)?.value,prop=one(one(src,'props')?.value,field)?.value;
            const type=safe(prop)&&one(prop,'type')?.value;
            if(!t.isArrayExpression(source)&&!t.isIdentifier(type,{name:'Array'}))throw Error('source_array_receiver_unproven');
            if(!t.isArrayExpression(one(initial,field)?.value))throw Error('target_array_bootstrap_unproven');
            arrayRoots.add(field);
          }
          function verify(fn){
            if(verified.has(fn))return;if(active.has(fn))throw Error('recursive_helper_unproven');
            if(!callable(fn))throw Error('source_callable_shape_unproven');active.add(fn);
            const root=getterPath(fn),inside=b=>b&&b.path.node.start>=fn.start&&b.path.node.end<=fn.end;
            root.traverse({
              Function(p){if(!p.isArrowFunctionExpression()||p.node.async||p.node.generator
                ||p.node.params.some(v=>!t.isIdentifier(v)))throw Error('nested_receiver_or_callback_unproven');},
              ReferencedIdentifier(p){const binding=p.scope.getBinding(p.node.name);
                if(!inside(binding)&&(binding||!globals.has(p.node.name)))throw Error('source_capture_unproven');},
              ThisExpression(p){if(!p.parentPath.isMemberExpression()||p.parent.object!==p.node)throw Error('source_instance_escape');},
              MemberExpression(p){const n=p.node;
                if(['__proto__','prototype','constructor'].includes(n.computed?n.property.value:n.property.name))throw Error('source_namespace_unproven');
                if(!t.isThisExpression(n.object))return;
                if(n.computed)throw Error('source_dynamic_instance_read');
                const field=n.property.name;
                if(p.parentPath.isCallExpression()&&p.parent.callee===n){
                  const helper=one(methods,field);if(!ordinary(field)||!callable(helper))throw Error('source_helper_unproven');
                  if(!helperNames.has(field)){
                    let fresh='__sourceMissingComputedHelper'+helperNames.size;while(used.has(fresh))fresh+='_';
                    used.add(fresh);helperNames.set(field,fresh);
                  }
                  verify(helper);return;
                }
                if(!fields.has(field)&&!(computedNames.has(field)&&one(targetComputed,field)))throw Error('source_state_read_unproven');
                if(fields.has(field)&&!one(initial,field)&&!one(one(dst,'dataTypes')?.value,field))throw Error('target_state_binding_missing');
                reads.add(field);
              },
              AssignmentExpression(p){if(!t.isIdentifier(p.node.left)||!inside(p.scope.getBinding(p.node.left.name)))
                throw Error('source_nonlocal_assignment');},
              UpdateExpression(p){if(!t.isIdentifier(p.node.argument)||!inside(p.scope.getBinding(p.node.argument.name)))
                throw Error('source_nonlocal_update');},
              UnaryExpression(p){if(p.node.operator==='delete')throw Error('source_delete_unproven');},
              AwaitExpression(){throw Error('source_async_getter');},YieldExpression(){throw Error('source_async_getter');},
              ThrowStatement(){throw Error('source_exception_effect_unproven');},TryStatement(){throw Error('source_exception_effect_unproven');},
              ForStatement(){throw Error('source_loop_mutation_unproven');},ForOfStatement(){throw Error('source_loop_mutation_unproven');},
              ForInStatement(){throw Error('source_loop_mutation_unproven');},WhileStatement(){throw Error('source_loop_mutation_unproven');},
              DoWhileStatement(){throw Error('source_loop_mutation_unproven');},
              SpreadElement(p){arrayRoot(p.node.argument)},
              NewExpression(p){const n=p.node;
                if(!t.isIdentifier(n.callee,{name:'Date'})||p.scope.getBinding('Date')||n.arguments.length>1)
                  throw Error('source_allocation_unproven');},
              CallExpression(p){const n=p.node,c=n.callee;
                if(n.optional||n.arguments.some(v=>t.isSpreadElement(v)))throw Error('source_dynamic_call');
                if(own(c))return; // Entire source helper is recursively verified.
                if(t.isIdentifier(c)){
                  if(!['Number','String','Boolean'].includes(c.name)||p.scope.getBinding(c.name))throw Error('source_call_capture_unproven');
                  return;
                }
                if(!t.isMemberExpression(c)||c.computed||c.optional)throw Error('source_dynamic_call');
                const method=c.property.name;
                if(t.isIdentifier(c.object,{name:'Math'})&&math.has(method)&&!p.scope.getBinding('Math'))return;
                if(t.isIdentifier(c.object,{name:'Date'})&&method==='now'&&!p.scope.getBinding('Date'))return;
                if(method==='setHours'){
                  const binding=t.isIdentifier(c.object)&&p.scope.getBinding(c.object.name),d=binding?.path.node;
                  if(!inside(binding)||binding.kind!=='const'||!binding.constant||!t.isVariableDeclarator(d)
                    ||!t.isNewExpression(d.init)||!t.isIdentifier(d.init.callee,{name:'Date'})||binding.path.scope.getBinding('Date'))
                    throw Error('source_date_mutation_not_fresh_local');
                  return;
                }
                if(!nativeQueries.has(method))throw Error('source_mutating_or_unknown_call');
                if(['filter','map','find','findIndex','some','every','reduce','reduceRight','slice','concat','join'].includes(method))arrayRoot(c.object);
              }
            });
            active.delete(fn);verified.add(fn);
          }
          verify(getter);
          for(const prop of src.properties)walk(prop,n=>{
            const left=t.isAssignmentExpression(n)?n.left:t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})?n.argument:null;
            if(own(left)&&helperNames.has(left.property.name))throw Error('source_helper_rebound');
          });
          function lower(n){
            if(!n||typeof n!=='object')return n;if(Array.isArray(n))return n.map(lower);
            if(t.isCallExpression(n)&&own(n.callee)&&helperNames.has(n.callee.property.name))
              return t.callExpression(t.identifier(helperNames.get(n.callee.property.name)),n.arguments.map(lower));
            if(own(n))return parser.parseExpression('this.data.get('+JSON.stringify(n.property.name)+')');
            const out={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra'].includes(k))out[k]=lower(v);return out;
          }
          const output=t.cloneNode(getter,true),declarations=[];
          for(const [method,fresh]of helperNames){const helper=one(methods,method);
            declarations.push(t.variableDeclaration('const',[t.variableDeclarator(t.identifier(fresh),
              t.arrowFunctionExpression(helper.params.map(p=>t.cloneNode(p,true)),lower(t.cloneNode(helper.body,true))))]));}
          output.body=lower(output.body);output.body.body.unshift(...declarations);
          const sourceHash=require('crypto').createHash('sha256').update(canonical(getter)+'\n'+
            [...helperNames.keys()].map(name=>canonical(one(methods,name))).join('\n')).digest('hex');
          const proof={name,reads:[...reads],arrays:[...arrayRoots],helpers:[...helperNames.keys()],source_body_sha256:sourceHash,
            contract:'source_owned_missing_readonly_getter_v9',existing_definitions_replaced:false,
            private_helpers_are_lexical_not_instance_calls:true,data_or_template_generated:false,
            scope:'source_internal_readonly_getter_and_closed_helper_graph_not_arbitrary_external_API_equivalence'};
          if(existing){
            const actual=t.cloneNode(existing,true);actual.key=t.identifier(name);actual.computed=false;
            const expected=t.cloneNode(output,true);expected.key=t.identifier(name);expected.computed=false;
            const landed=canonical(actual)===canonical(expected);
            if(landed)result.proofs.push({...proof,landed:true});
            else if(right.descriptor.script.content.slice(existing.start,existing.end).includes('__sourceReadonlyComputed_v9:'+sourceHash)){
              result.findings.push({code:'source_readonly_computed_repair_drift',location:'script.computed.'+name,
                message:'The source-owned repaired getter or its lexical helper no longer matches the complete source body.'});
              result.proofs.push({...proof,landed:false});
            }else result.reviews.push({name,reason:'existing_definition_not_source_matched_not_replaced'});
            continue;
          }
          const raw=generate(output,{comments:false}).code,brace=raw.indexOf('{');
          const text=raw.slice(0,brace+1)+'/*__sourceReadonlyComputed_v9:'+sourceHash+'*/'+raw.slice(brace+1);
          proposals.push({name,text,proof});
        }catch(e){result.reviews.push({name,reason:e.message});}
      }
      if(!proposals.length)return result;
      const body=proposals.map(p=>p.text).join(',\n'),offset=right.descriptor.script.loc.start.offset;
      const edit=targetComputed?{start:offset+targetComputed.start+1,end:offset+targetComputed.start+1,
        replacement:body+(targetComputed.properties.length?',\n':'')}
        :{start:offset+dst.start+1,end:offset+dst.start+1,replacement:'computed:{'+body+'},\n'};
      result.proofs.push(...proposals.map(p=>({...p.proof,landed:false})));
      if(repair){result.code=code.slice(0,edit.start)+edit.replacement+code.slice(edit.end);
        parser.parse(parse(result.code).descriptor.script.content,{sourceType:'unambiguous'});
        result.changes.push('restored_source_missing_readonly_computed_v9');}
      return result;
    }catch(e){return {...result,error:e.message};}
  }
  return {run};
};
