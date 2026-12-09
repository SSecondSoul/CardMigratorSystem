const engineRequire=require('node:module').createRequire(require('node:path').join(__dirname,'../migration_system/engine/migration_pipeline/utils/source_existing_computed_semantics.cjs'));
// Source-bound correction of an EXISTING source-matched readonly getter. Only its
// closed helper graph becomes lexical; public methods and templates stay intact.
function analyzeComputedHelpers(source,code,require){
  const result={edits:[],proofs:[],findings:[],reviews:[]};
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    traverse=require('@babel/traverse').default,generate=require('@babel/generator').default,
    {one,safe,declared,clean,sourceParent,registered,walk}=require('./source_render_call_semantics.cjs'),
    {parentOf,key}=require('./inline_identifier_recovery.cjs');
  const ordinary=s=>typeof s==='string'&&/^[A-Za-z][\w$]*$/.test(s)&&!['__proto__','prototype','constructor'].includes(s);
  const reserved=new Set(['data','watch','fire','initData','inited','attached','disposed','errorCaptured']);
  const globals=new Set(['Math','Number','String','Boolean','undefined','NaN','Infinity']);
  const queries=new Set(['map','filter','find','some','every','reduce','slice','concat','join','includes','indexOf','toFixed','toString','trim','toLowerCase','toUpperCase']);
  const math=new Set(['min','max','abs','floor','ceil','round','pow','sqrt']);
  const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&t.isIdentifier(n.property);
  const fn=(o,name)=>{const p=one(o,name),f=t.isObjectMethod(p)?p:p?.value;
    return f&&(t.isObjectMethod(f)&&f.kind==='method'||t.isFunctionExpression(f)&&!f.id)&&!f.async&&!f.generator
      &&!f.body.directives?.length&&f.params.every(t.isIdentifier)&&new Set(f.params.map(p=>p.name)).size===f.params.length
      ?t.objectMethod('method',t.identifier(name),f.params.map(p=>t.cloneNode(p,true)),t.cloneNode(f.body,true)):null;};
  const canonical=n=>generate(clean(n),{compact:true,comments:false}).code;
  const tree=f=>t.file(t.program([t.expressionStatement(t.objectExpression([t.cloneNode(f,true)]))]));
  const semantic=f=>{const ast=tree(f),bindings=[],names=new Set();
    traverse(ast,{Identifier(p){names.add(p.node.name);},ReferencedIdentifier(p){
      if(!p.scope.getBinding(p.node.name)&&!globals.has(p.node.name))throw Error('unmatched_free_capture');},
      BindingIdentifier(p){const b=p.scope.getBinding(p.node.name);if(b&&!bindings.includes(b))bindings.push(b);}});
    let prefix='__computedCanonicalTemp_';while([...names].some(n=>n.startsWith(prefix)))prefix+='_';
    bindings.forEach((b,i)=>b.scope.rename(b.identifier.name,prefix+i));
    bindings.forEach((b,i)=>b.scope.rename(b.identifier.name,'__sourceClosedLocal'+i));
    return canonical(ast.program.body[0].expression);};
  function normalized(f,source,fields){const ast=tree(f);let root;
    traverse(ast,{ObjectMethod(p){root=p;p.stop();}});
    if(!source)root.traverse({CallExpression(p){const n=p.node,c=n.callee;
      if(!t.isMemberExpression(c)||c.computed||!t.isIdentifier(c.property,{name:'get'})||!own(c.object)
        ||c.object.property.name!=='data'||n.optional||n.arguments.length!==1||!t.isStringLiteral(n.arguments[0]))return;
      const parts=n.arguments[0].value.split('.');if(!parts.every(ordinary)||!fields.has(parts[0]))return;
      p.replaceWith(parts.reduce((o,k)=>t.memberExpression(o,t.identifier(k)),t.thisExpression()));p.skip();}});
    const read=n=>own(n)&&fields.has(n.property.name)||t.isMemberExpression(n)&&!n.computed&&ordinary(n.property.name)&&read(n.object);
    let changed=true;while(changed){changed=false;root.scope.crawl();
      for(const statement of root.get('body.body')){
        if(!statement.isVariableDeclaration({kind:'const'}))continue;
        for(const declaration of statement.get('declarations')){const n=declaration.node;
          if(!t.isIdentifier(n.id)||!read(n.init))continue;
          const binding=declaration.scope.getBinding(n.id.name);if(!binding?.constant)continue;
          binding.referencePaths.forEach(p=>p.replaceWith(t.cloneNode(n.init,true)));
          declaration.remove();if(statement.node&&!statement.node.declarations.length)statement.remove();changed=true;break;}
        if(changed)break;}}
    return root.node;
  }
  function omittedMapProjection(sourceGetter,targetGetter,fields){
    const candidateNodes=[]
    const probe=tree(sourceGetter)
    traverse(probe,{CallExpression(p){const n=p.node;
      if(t.isMemberExpression(n.callee)&&!n.callee.computed&&t.isIdentifier(n.callee.property,{name:'map'})
        &&n.arguments.length===1&&t.isArrowFunctionExpression(n.arguments[0])&&!n.arguments[0].async)
        candidateNodes.push(candidateNodes.length);
    }})
    let matches=0
    for(const position of candidateNodes){
      const ast=tree(sourceGetter);let changed=false,index=0
      traverse(ast,{CallExpression(p){const n=p.node;
        if(t.isMemberExpression(n.callee)&&!n.callee.computed&&t.isIdentifier(n.callee.property,{name:'map'})
          &&n.arguments.length===1&&t.isArrowFunctionExpression(n.arguments[0])&&!n.arguments[0].async&&index++===position){
          p.replaceWith(t.cloneNode(p.node.callee.object,true));p.skip();changed=true;
        }
      }})
      if(changed&&semantic(normalized(ast.program.body[0].expression.properties[0],true,fields))===semantic(normalized(targetGetter,false,fields)))matches++
    }
    return matches===1
  }
  function matchedDefinition(source,target,fields,allowDependencies){
    if(semantic(normalized(source,true,fields))===semantic(normalized(target,false,fields)))return true;
    if(!allowDependencies||target.params.length<=source.params.length)return false;
    // Legacy dependency lifting adds one explicit argument per first Source read.
    // Parameter names are not evidence: substitute bindings and compare the whole
    // body. The original public method and every existing call remain untouched.
    const reads=[];walk(source.body,n=>{if(own(n)&&fields.has(n.property.name)&&!reads.includes(n.property.name))reads.push(n.property.name)});
    if(reads.length!==target.params.length-source.params.length)return false;
    const ast=tree(target);let root;traverse(ast,{ObjectMethod(p){root=p;p.stop();}});
    for(let i=0;i<reads.length;i++){
      const param=root.node.params[source.params.length+i],binding=root.scope.getBinding(param.name);
      if(!binding?.constant)return false;
      for(const ref of binding.referencePaths)ref.replaceWith(t.memberExpression(t.thisExpression(),t.identifier(reads[i])));
    }
    root.node.params=root.node.params.slice(0,source.params.length);
    return semantic(normalized(source,true,fields))===semantic(normalized(root.node,false,fields));
  }
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script;
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return result;
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta);
    if(!safe(sr)||!safe(tr))return result;
    const methodContainers=new Set(),sourceQueue=[sr],sourceSeen=new Set();
    while(sourceQueue.length){const owner=sourceQueue.shift();if(sourceSeen.has(owner))continue;sourceSeen.add(owner);
      for(const k of ['methods','computed']){const container=one(owner,k)?.value;if(container)methodContainers.add(container);}
      const registry=one(owner,'components')?.value;if(safe(registry))for(const p of registry.properties){
        const tag=key(p).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),child=registered(sa,owner,tag,false);
        if(child)sourceQueue.push(child.object);}}
    let targetScope,unsafe=false;
    for(const [ast,side]of [[sa,'source'],[ta,'target']])traverse(ast,{Program(p){
      if(side==='target')targetScope=p.scope;if([...globals].some(n=>p.scope.getBinding(n)))unsafe=true;},
      ObjectMethod(p){if(['get','set'].includes(p.node.kind)||p.node.computed
        ||side==='source'&&new Set([...queries,'valueOf']).has(key(p.node))&&!methodContainers.has(p.parent))unsafe=true;},
      ObjectProperty(p){if(side!=='source')return;
        if(p.node.computed&&t.isFunction(p.node.value))unsafe=true;
        if(new Set([...queries,'valueOf']).has(key(p.node))&&!methodContainers.has(p.parent)
          &&!(t.isStringLiteral(p.node.value)||t.isNumericLiteral(p.node.value)||t.isBooleanLiteral(p.node.value)
            ||t.isNullLiteral(p.node.value)||t.isArrayExpression(p.node.value)||t.isObjectExpression(p.node.value)))unsafe=true;},
      ReferencedIdentifier(p){if(['Proxy','Reflect','eval','Function'].includes(p.node.name))unsafe=true;},
      // Unrelated native browser actions are not readonly getter allocations.
      // verify() still rejects every NewExpression in the selected getter graph.
      NewExpression(p){if(!t.isIdentifier(p.node.callee)||!['Date','Array','Object','Promise','Set','Map','Blob','Notification'].includes(p.node.callee.name)
        ||p.scope.getBinding(p.node.callee.name))unsafe=true;},
      MemberExpression(p){const n=p.node,name=n.computed?n.property.value:n.property.name;
        if(['__proto__','prototype','constructor','defineProperty','defineProperties','setPrototypeOf','__defineGetter__','__defineSetter__'].includes(name)
          ||t.isIdentifier(p.node.object,{name:'Object'})&&name==='create')unsafe=true;},
      AssignmentExpression(p){mutated(p.node.left)},UpdateExpression(p){mutated(p.node.argument)},
      UnaryExpression(p){if(p.node.operator==='delete')mutated(p.node.argument)}});
    function mutated(n){if(t.isMemberExpression(n)&&queries.has(n.computed?n.property.value:n.property.name))unsafe=true;
      while(t.isMemberExpression(n))n=n.object;
      if(t.isIdentifier(n)&&[...globals,'Array','Object','Reflect','san','DataTypes','globalThis','window'].includes(n.name))unsafe=true;}
    const san=targetScope.getBinding('san'),native=san?.path.node.init;
    if(unsafe||targetScope.getBinding('module')||targetScope.getBinding('require')||san?.kind!=='const'||!san.constant
      ||!t.isCallExpression(native)||!t.isIdentifier(native.callee,{name:'require'})||native.arguments.length!==1
      ||!t.isStringLiteral(native.arguments[0],{value:'san'}))return result;
    for(const r of san.referencePaths){if(!r.parentPath.isMemberExpression()||r.parent.object!==r.node||r.parent.computed)unsafe=true;
      if(r.parent.property?.name==='DataTypes'){const p=r.parentPath.parentPath;
        if(!(p.isMemberExpression()&&!p.node.computed)&&!(p.isVariableDeclarator()&&t.isIdentifier(p.node.id,{name:'DataTypes'})))unsafe=true;}}
    const dt=targetScope.getBinding('DataTypes');
    if(dt){if(dt.kind!=='const'||!dt.constant||canonical(dt.path.node.init)!=='san.DataTypes')unsafe=true;
      for(const r of dt.referencePaths)if(!r.parentPath.isMemberExpression()||r.parent.object!==r.node||r.parent.computed)unsafe=true;}
    walk(ta,n=>{if(t.isCallExpression(n)&&t.isIdentifier(n.callee,{name:'require'})&&n.arguments.length===1
      &&t.isStringLiteral(n.arguments[0],{value:'san'})&&n!==native)unsafe=true;});
    if(unsafe)return result;
    const queue=[[sr,tr,'@parent',null]],seen=new Set(),edits=[],sourceUsed=new Set();walk(sa,n=>{if(t.isIdentifier(n))sourceUsed.add(n.name)});
    while(queue.length){const [s,d,componentPath,componentIdentifier]=queue.shift();if(seen.has(d))continue;seen.add(d);
      const registry=one(s,'components')?.value;
      if(safe(registry))for(const tag of new Set(registry.properties.map(p=>key(p).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()))){
        const a=registered(sa,s,tag,false),b=registered(ta,d,tag,true);if(a&&b)queue.push([a.object,b.object,componentPath+'.'+tag,b.name]);}
      if(['mixins','extends','setup'].some(k=>one(s,k)||one(d,k)))continue;
      const sc=one(s,'computed')?.value,dc=one(d,'computed')?.value,methods=one(s,'methods')?.value;
      if(!safe(sc)||!safe(dc)||!safe(methods))continue;
      const fields=declared(s,true),computed=new Set(sc.properties.map(key));
      if([...fields].some(name=>one(methods,name)||computed.has(name)))continue;
      const allFields=new Set([...fields,...computed]),targetFields=declared(d,false);
      for(const getter of sc.properties){const name=key(getter),sourceGetter=fn(sc,name),actualGetter=fn(dc,name);
        if(!sourceGetter||sourceGetter.params.length||!actualGetter||actualGetter.params.length||!ordinary(name))continue;
        const helpers=new Map(),checking=new Set(),verified=new Set(),dependencies=new Set(),used=new Set(sourceUsed);
        const existing=one(dc,name),raw=y.content.slice(existing.start,existing.end),marked=raw.includes('__sourceReadonlyComputed_v16:');
        try{
          function verify(f,kind){const id=kind+':'+f.key.name;if(verified.has(id))return;
            if(checking.has(id))throw Error('recursive_graph');checking.add(id);
            const target=fn(kind==='getter'?dc:d,f.key.name);
            if(!target||!(kind==='getter'&&f.key.name===name)
              &&!matchedDefinition(f,target,allFields,kind==='method'))throw Error('full_body_mismatch');
            const ast=tree(f);let root;traverse(ast,{ObjectMethod(p){root=p;p.stop();}});
            root.traverse({Function(p){if(!p.isArrowFunctionExpression()||p.node.async||p.node.params.some(n=>!t.isIdentifier(n))
                ||!p.parentPath.isCallExpression()||!t.isMemberExpression(p.parent.callee)
                ||!['map','filter','find','some','every','reduce'].includes(p.parent.callee.property.name))throw Error('escaping_callback');},
              ReferencedIdentifier(p){if(!p.scope.getBinding(p.node.name)&&!globals.has(p.node.name))throw Error('free_capture');},
              ThisExpression(p){if(!p.parentPath.isMemberExpression()||p.parent.object!==p.node)throw Error('instance_escape');},
              MemberExpression(p){const n=p.node;if(!t.isThisExpression(n.object))return;
                if(n.computed)throw Error('dynamic_instance_read');const field=n.property.name;
                if(p.parentPath.isCallExpression()&&p.parent.callee===n){
                  if(reserved.has(field))throw Error('native_instance_method');const m=fn(methods,field);
                  if(!m||!ordinary(field)||p.parent.arguments.length!==m.params.length)throw Error('helper_shape');
                  if(!helpers.has(field)){let fresh='__sourceComputedHelper'+helpers.size;while(used.has(fresh))fresh+='_';used.add(fresh);helpers.set(field,fresh);}
                  verify(m,'method');return;}
                if(fields.has(field)){if(!targetFields.has(field))throw Error('missing_target_data_binding');return;}
                if(computed.has(field)){dependencies.add(field);const c=fn(sc,field);if(!c||c.params.length)throw Error('computed_dependency_shape');verify(c,'getter');return;}
                throw Error('unknown_state_read');},
              AssignmentExpression(){throw Error('mutation');},UpdateExpression(){throw Error('mutation');},
              UnaryExpression(p){if(p.node.operator==='delete')throw Error('mutation');},
              NewExpression(){throw Error('allocation');},ThrowStatement(){throw Error('throw');},TryStatement(){throw Error('exception_control');},
              AwaitExpression(){throw Error('async');},YieldExpression(){throw Error('async');},
              ForStatement(){throw Error('loop');},ForOfStatement(){throw Error('loop');},ForInStatement(){throw Error('loop');},
              WhileStatement(){throw Error('loop');},DoWhileStatement(){throw Error('loop');},
              CallExpression(p){const n=p.node,c=n.callee;if(n.optional)throw Error('optional_call');if(own(c))return;
                if(t.isIdentifier(c)&&['Number','String','Boolean'].includes(c.name)&&!p.scope.getBinding(c.name))return;
                if(t.isMemberExpression(c)&&!c.computed&&!c.optional){
                  if(t.isIdentifier(c.object,{name:'Math'})&&math.has(c.property.name)&&!p.scope.getBinding('Math'))return;
                  if(queries.has(c.property.name))return;}
                throw Error('unknown_call');}
            });checking.delete(id);verified.add(id);
          }
          const mapOmission=omittedMapProjection(sourceGetter,actualGetter,allFields);
          if(mapOmission)result.findings.push({code:'source_existing_readonly_map_projection_not_landed',location:componentPath+'.computed.'+name,
            message:'The corresponding Source getter map(callback) projection was replaced by its receiver; the remaining getter shape matches. Closed helper/dependency proofs are still required before repair.'});
          verify(sourceGetter,'getter');if(!helpers.size&&!mapOmission&&!marked)continue;
          // Any internal helper rebinding invalidates the lexical-copy proof.
          for(const owner of [s,d])walk(owner,n=>{
            const lhs=t.isAssignmentExpression(n)?n.left:t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})?n.argument:null;
            if(t.isMemberExpression(lhs)&&t.isThisExpression(lhs.object)&&(lhs.computed||helpers.has(lhs.property.name)))throw Error('helper_rebound');});
          function lower(n){if(!n||typeof n!=='object')return n;if(Array.isArray(n))return n.map(lower);
            if(t.isCallExpression(n)&&own(n.callee)&&helpers.has(n.callee.property.name))return t.callExpression(t.identifier(helpers.get(n.callee.property.name)),n.arguments.map(lower));
            if(own(n)&&allFields.has(n.property.name))return parser.parseExpression('this.data.get('+JSON.stringify(n.property.name)+')');
            const out={...n};for(const[k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra'].includes(k))out[k]=lower(v);return out;}
          const output=t.cloneNode(sourceGetter,true),defs=[];
          for(const [method,fresh]of helpers){const m=fn(methods,method);defs.push(t.variableDeclaration('const',[
            t.variableDeclarator(t.identifier(fresh),t.arrowFunctionExpression(m.params.map(p=>t.cloneNode(p,true)),lower(m.body)))]));}
          output.body=lower(output.body);output.body.body.unshift(...defs);
          const sourceHash=require('crypto').createHash('sha256').update(JSON.stringify([
            componentPath,canonical(sourceGetter),[...helpers.keys()].map(n=>canonical(fn(methods,n))),
            [...dependencies].sort().map(n=>canonical(fn(sc,n)))])).digest('hex');
          const landed=semantic(actualGetter)===semantic(output);
          const proof={name,component_path:componentPath,contract:'source_owned_existing_readonly_getter_v16',
            target_component_identifier:componentIdentifier,
            source_body_sha256:sourceHash,landed,existing_definitions_replaced:true,
            helpers:[...helpers.keys()],computed_dependencies:[...dependencies],public_methods_changed:false,
            private_helpers_are_lexical_not_instance_calls:true,data_or_template_generated:false,
            scope:'source_internal_ordinary_JSON_readonly_graph_not_arbitrary_external_objects'};
          if(landed){result.proofs.push(proof);continue;}
          const matches=semantic(normalized(sourceGetter,true,allFields))===semantic(normalized(actualGetter,false,allFields));
          if(marked)result.findings.push({code:'source_existing_readonly_computed_repair_drift',
            location:componentPath+'.computed.'+name,message:'The repaired getter no longer matches its complete source getter/helper graph.'});
          if(!matches&&!mapOmission){result.reviews.push({component_path:componentPath,name,reason:'existing_definition_not_source_matched_not_replaced'});continue;}
          proof.repair_admission=mapOmission?'closed_single_source_map_omission_v76':'source_matched_existing_getter';
          result.proofs.push(proof);
          const generated=generate(output,{comments:false}).code,brace=generated.indexOf('{'),
            replacement=generated.slice(0,brace+1)+'/*__sourceReadonlyComputed_v16:'+sourceHash+'*/'+generated.slice(brace+1);
          edits.push({start:y.loc.start.offset+existing.start,end:y.loc.start.offset+existing.end,replacement,
            rule:mapOmission?'source_existing_readonly_map_projection_v76':'source_existing_readonly_computed_helpers_v16',source_method:name,
            helpers:[...helpers.keys()],computed_dependencies:[...dependencies],public_methods_changed:false,
            scope:'source_internal_ordinary_JSON_readonly_graph_not_arbitrary_external_objects'});
        }catch(error){result.reviews.push({component_path:componentPath,name,reason:error.message});
          if(marked)result.findings.push({code:'source_existing_readonly_computed_repair_drift',location:componentPath+'.computed.'+name,
            message:'The repaired getter source graph, dependency or helper witness is no longer proven.'});}
      }
    }
    edits.sort((a,b)=>b.start-a.start);if(edits.some((e,i)=>i&&e.end>edits[i-1].start))throw Error('overlapping_getter_edits');
    result.edits=edits;return result;
  }catch(error){return {...result,edits:[],error:error.message};}
}

function computedHelperCallEdits(source,code,require){return analyzeComputedHelpers(source,code,engineRequire).edits;}

// Local CommonJS require keeps the engine independent of development scripts.
exports.analyzeComputedHelpers=(source,code)=>analyzeComputedHelpers(source,code,engineRequire);
exports.computedHelperCallEdits=(source,code)=>computedHelperCallEdits(source,code,engineRequire);
exports.run=function(source,code,repair=false){
  const analysis=analyzeComputedHelpers(source,code,engineRequire);
  let candidate=code;
  if(repair&&!analysis.error)for(const edit of analysis.edits)
    candidate=candidate.slice(0,edit.start)+edit.replacement+candidate.slice(edit.end);
  return {...analysis,code:candidate,changes:candidate!==code?['restored_source_existing_readonly_computed_helpers_v16']:[],
    candidate_proposal_only:true};
};


if(require.main===module){try{const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(exports.run(input.source,input.code,input.repair===true)));}catch(e){process.stdout.write(JSON.stringify({error:e.message}));}}
