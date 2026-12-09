'use strict';
// Bounded evaluator-input audit only. It never edits component code or changes
// tree/pixel comparisons. Unsupported reflection/escapes retain uncontrolled
// execution; this is not an arbitrary JavaScript non-interference theorem.
const path=require('node:path'),engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json'));
function inspectPair(source,code){
  const {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),traverse=engine('@babel/traverse').default,t=engine('@babel/types'),
    dom=engine('@vue/compiler-dom');
  const result={eligible:false,needed:false,uses_random:false,uses_date:false,reviews:[],production_admission:false,
    original_code_rewritten:false,native_timers_and_message_channel_unchanged:true,
    input_control_only_not_semantic_waiver:true};
  const dateMethods=new Set(['getTime','getDate','getDay','getMonth','getFullYear','getHours','getMinutes','getSeconds','getMilliseconds',
    'getUTCDate','getUTCDay','getUTCMonth','getUTCFullYear','getUTCHours','getUTCMinutes','getUTCSeconds','getUTCMilliseconds',
    'getTimezoneOffset','toString','toDateString','toTimeString','toISOString','toUTCString','toJSON',
    'toLocaleString','toLocaleDateString','toLocaleTimeString','valueOf','setTime','setDate','setMonth','setFullYear','setHours',
    'setMinutes','setSeconds','setMilliseconds','setUTCDate','setUTCMonth','setUTCFullYear','setUTCHours','setUTCMinutes','setUTCSeconds','setUTCMilliseconds']);
  const reflection=new Set(['constructor','prototype','__proto__','getPrototypeOf','setPrototypeOf','getOwnPropertyDescriptor',
    'getOwnPropertyDescriptors','getOwnPropertyNames','getOwnPropertySymbols','defineProperty','defineProperties',
    '__defineGetter__','__defineSetter__','caller','callee','arguments','eval','Function']);
  function fail(side,reason){result.reviews.push({side,reason});}
  function astAudit(ast,side,template=false){
    const dates=new Set();
    const global=(p,name)=>t.isIdentifier(p.node,{name})&&!p.scope.getBinding(name);
    const nativeDate=n=>t.isNewExpression(n)&&t.isIdentifier(n.callee,{name:'Date'});
    const {one,safe,declared}=engine('./migration_pipeline/utils/source_render_call_semantics.cjs');
    function nativeDateReference(ref){
      const parent=ref.parentPath;
      if(parent.isMemberExpression()&&parent.node.object===ref.node&&!parent.node.computed&&dateMethods.has(parent.node.property.name)
        &&parent.parentPath.isCallExpression()&&parent.parentPath.node.callee===parent.node&&!parent.parentPath.node.optional)return true;
      if(parent.isBinaryExpression()&&['<','<=','>','>=','-'].includes(parent.node.operator))return true;
      if(parent.isNewExpression()&&t.isIdentifier(parent.node.callee,{name:'Date'})&&!parent.scope.getBinding('Date'))return true;
      if(parent.isCallExpression()&&t.isIdentifier(parent.node.callee)&&['Number','String','Boolean','isNaN','isFinite'].includes(parent.node.callee.name)
        &&!parent.scope.getBinding(parent.node.callee.name))return true;
      return false;
    }
    function closedDateConsumer(ref){
      const call=ref.parentPath,c=call.node.callee;
      if(!call.isCallExpression()||call.node.optional||!t.isMemberExpression(c)||c.computed||!t.isThisExpression(c.object))return false;
      const method=call.findParent(p=>p.isObjectMethod());if(!method)return false;
      let owner=method.parentPath;
      if(owner.parentPath.isObjectProperty()&&['methods','computed'].includes(owner.parentPath.node.key.name??owner.parentPath.node.key.value))owner=owner.parentPath.parentPath;
      if(!safe(owner.node)||['mixins','extends','setup'].some(name=>one(owner.node,name)))return false;
      const name=c.property.name,container=one(owner.node,'methods')?.value??owner.node,fn=one(container,name),index=call.node.arguments.indexOf(ref.node);
      if(!t.isObjectMethod(fn)||fn.async||fn.generator||fn.kind!=='method'||index<0||call.node.arguments.some(t.isSpreadElement)
        ||call.node.arguments.length!==fn.params.length||fn.params.some(p=>!t.isIdentifier(p))
        ||declared(owner.node,side==='source').has(name))return false;
      let rebound=false,helper;
      owner.traverse({ObjectMethod(p){if(p.node===fn)helper=p;},AssignmentExpression(p){const left=p.node.left;
        if(t.isMemberExpression(left)&&t.isThisExpression(left.object)&&(left.computed||left.property.name===name))rebound=true;},
        UpdateExpression(p){const left=p.node.argument;if(t.isMemberExpression(left)&&t.isThisExpression(left.object)&&(left.computed||left.property.name===name))rebound=true;},
        ThisExpression(p){if(!p.parentPath.isMemberExpression()||p.parent.object!==p.node
          ||p.parent.computed||['$options','$data','$parent','$root','$refs'].includes(p.parent.property.name))rebound=true;}});
      // Source option objects must not escape to unknown code before the
      // component is created; a mutable option alias could replace the helper.
      if(owner.parentPath.isVariableDeclarator()){
        const id=owner.parentPath.node.id,b=t.isIdentifier(id)&&owner.parentPath.scope.getBinding(id.name);
        if(!b?.constant)rebound=true;
        else for(const use of b.referencePaths){
          const prop=use.parentPath,container=prop.parentPath,registry=container?.parentPath;
          if(!prop.isObjectProperty()||prop.node.value!==use.node||!container?.isObjectExpression()
            ||!registry?.isObjectProperty()||(registry.node.key.name??registry.node.key.value)!=='components')rebound=true;
        }
      }
      const binding=helper?.scope.getBinding(fn.params[index].name);
      return !rebound&&binding?.constant&&binding.referencePaths.every(nativeDateReference);
    }
    traverse(ast,{Scope(p){if(['Date','Math'].some(name=>p.scope.hasOwnBinding(name)))fail(side,'temporal_global_shadowed');},
      VariableDeclarator(p){if(nativeDate(p.node.init)&&t.isIdentifier(p.node.id)&&!p.scope.getBinding('Date')){
        const binding=p.scope.getBinding(p.node.id.name);if(!binding?.constant)fail(side,'date_local_rebound');else dates.add(binding);}},
      ObjectProperty(p){const name=p.node.computed?p.node.key.value:p.node.key.name??p.node.key.value;
        if(['Date','Math'].includes(name))fail(side,'temporal_name_in_component_namespace');},
      ObjectMethod(p){if(['Date','Math'].includes(p.node.key.name??p.node.key.value))fail(side,'temporal_name_in_component_namespace');},
      StringLiteral(p){if(['Date','Math'].includes(p.node.value)&&p.parentPath.isArrayExpression())fail(side,'temporal_prop_namespace_unproven');},
      ReferencedIdentifier(p){
        const name=p.node.name;
        if(!p.scope.getBinding(name)&&['Reflect','Proxy','Function','eval','Symbol','performance','Intl','Temporal'].includes(name))fail(side,'uncontrolled_clock_or_reflection:'+name);
        if(global(p,'Math')){
          const member=p.parentPath;if(!member.isMemberExpression()||member.node.object!==p.node||member.node.computed)fail(side,'math_namespace_escape');
        }
        if(global(p,'Date')){
          result.uses_date=true;
          const parent=p.parentPath;
          if((parent.isNewExpression()||parent.isCallExpression())&&parent.node.callee===p.node)return;
          if(parent.isMemberExpression()&&parent.node.object===p.node&&!parent.node.computed
            &&['now','parse','UTC'].includes(parent.node.property.name)&&parent.parentPath.isCallExpression()
            &&parent.parentPath.node.callee===parent.node&&!parent.parentPath.node.optional)return;
          fail(side,'date_constructor_identity_or_escape');
        }
        if(!p.scope.getBinding(name)&&['window','globalThis','self'].includes(name)){
          const member=p.parentPath;
          if(member.isBinaryExpression({operator:'in'})&&member.node.right===p.node&&t.isStringLiteral(member.node.left))return;
          if(member.isUnaryExpression({operator:'typeof'}))return;
          if(!member.isMemberExpression()||member.node.object!==p.node||member.node.computed
            ||['Date','Math'].includes(member.node.property.name))fail(side,'global_temporal_namespace_access');
        }
      },
      MemberExpression(p){
        const n=p.node,name=n.computed?n.property.value:n.property.name;
        if(reflection.has(name))fail(side,'reflective_member:'+name);
        if(t.isIdentifier(n.object,{name:'Math'})&&!p.scope.getBinding('Math')&&name==='random'){
          result.uses_random=true;
          if(n.computed||!p.parentPath.isCallExpression()||p.parent.callee!==n||p.parent.optional||p.parent.arguments.length)
            fail(side,'random_function_identity_or_escape');
        }
        if(t.isIdentifier(n.object)&&['crypto'].includes(n.object.name)&&!p.scope.getBinding(n.object.name))fail(side,'uncontrolled_random_source');
      },
      AssignmentExpression(p){let root=p.node.left;while(t.isMemberExpression(root))root=root.object;
        if(t.isIdentifier(root)&&['Date','Math','window','globalThis','self'].includes(root.name)&&!p.scope.getBinding(root.name))fail(side,'temporal_runtime_mutation');},
      UpdateExpression(p){let root=p.node.argument;while(t.isMemberExpression(root))root=root.object;
        if(t.isIdentifier(root)&&['Date','Math','window','globalThis','self'].includes(root.name)&&!p.scope.getBinding(root.name))fail(side,'temporal_runtime_mutation');},
      UnaryExpression(p){if(p.node.operator==='delete')fail(side,'dynamic_property_deletion');},
      NewExpression(p){if(!nativeDate(p.node)||p.scope.getBinding('Date'))return;
        if(p.parentPath.isVariableDeclarator()&&p.parent.init===p.node&&t.isIdentifier(p.parent.id))return;
        if(p.parentPath.isMemberExpression()&&p.parent.object===p.node&&!p.parent.computed&&dateMethods.has(p.parent.property.name)
          &&p.parentPath.parentPath.isCallExpression()&&p.parentPath.parentPath.node.callee===p.parent)return;
        fail(side,'allocated_date_escapes_local_native_uses');
      }});
    for(const binding of dates)for(const ref of binding.referencePaths){
      if(nativeDateReference(ref)||closedDateConsumer(ref))continue;
      fail(side,'date_instance_escapes_native_value_operations');
    }
  }
  function auditTemplate(text,side,source){
    const errors=[],tree=dom.parse(text,{onError:e=>errors.push(e)});
    if(errors.length){fail(side,'template_input_audit_parse_failed');return;}
    const audit=raw=>{
      if(!/\b(Date|Math|Reflect|Proxy|Function|eval|Symbol|performance|Intl|Temporal|window|globalThis|self|crypto)\b/.test(raw)
        &&!/(constructor|prototype|__proto__|getPrototypeOf|defineProperty)/.test(raw))return;
      try{const expression=parser.parseExpression(raw);astAudit(t.file(t.program([t.expressionStatement(expression)])),side,true);}
      catch{fail(side,'template_temporal_expression_unproven');}
    };
    const visit=node=>{
      if(node.type===5)audit(node.content.content);
      if(node.type===1)for(const prop of node.props){
        if(source&&prop.type===7&&prop.exp){if(prop.name==='for'){const m=/\s+(?:in|of)\s+([\s\S]+)$/.exec(prop.exp.content);if(m)audit(m[1]);}else audit(prop.exp.content);}
        if(!source&&prop.type===6&&prop.value){for(const m of prop.value.content.matchAll(/\{\{([\s\S]*?)\}\}|\{=([\s\S]*?)=\}/g))audit(m[1]??m[2]);
          if(prop.name.startsWith('on-'))audit(prop.value.content);}
      }
      for(const child of node.children??[])visit(child);
    };visit(tree);
  }
  try{
    let targetAudit=code;
    if(code.includes('__sourcePrimitiveRenderArtifact_v58')){
      const owned=engine('./migration_pipeline/utils/source_owned_primitive_watch.cjs').inspectOwnedPrimitive(source,code,engine);
      if(!owned.landed)fail('target','owned_runtime_projection_not_freshly_proven');
      else{
        targetAudit=owned.projection;
        result.verified_target_inspection_projection={contract:'source_owned_primitive_render_artifact_v64',
          original_artifact_sha256:owned.artifact_sha256,
          projection_sha256:engine('crypto').createHash('sha256').update(targetAudit).digest('hex'),
          actual_executed_code_changed:false};
      }
    }
    for(const [side,text]of [['source',source],['target',targetAudit]]){
      const parsed=parse(text);if(parsed.errors.length||!parsed.descriptor.script||parsed.descriptor.scriptSetup)throw Error('input_audit_sfc_unproven');
      const ast=parser.parse(parsed.descriptor.script.content,{sourceType:'unambiguous'});astAudit(ast,side);
      if(parsed.descriptor.template)auditTemplate(parsed.descriptor.template.content,side,side==='source');
      traverse(ast,{ObjectProperty(p){if((p.node.key.name??p.node.key.value)!=='template')return;
        const v=p.node.value;if(t.isStringLiteral(v))auditTemplate(v.value,side,side==='source');
        else if(t.isTemplateLiteral(v)&&!v.expressions.length)auditTemplate(v.quasis[0].value.cooked,side,side==='source');
        else fail(side,'inline_template_not_static');}});
    }
    result.reviews=[...new Map(result.reviews.map(row=>[row.side+':'+row.reason,row])).values()];
    result.needed=result.uses_random||result.uses_date;result.eligible=result.reviews.length===0;
    return result;
  }catch(error){return {...result,error:error.message};}
}
exports.inspectPair=inspectPair;
if(require.main===module){const p=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(inspectPair(p.source,p.code)));}
