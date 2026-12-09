// Read-only SOURCE-INTERNAL key-domain proof; never an arbitrary-public-key or Target-body waiver.
const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const fromEngine=createRequire(path.join(__dirname,'../../package.json'));
const parser=fromEngine('@babel/parser'),t=fromEngine('@babel/types'),traverse=fromEngine('@babel/traverse').default;
const dom=fromEngine('@vue/compiler-dom'),{parse}=fromEngine('@vue/compiler-sfc');
const {createHash}=require('crypto');
const {one,safe,sourceParent,registered,walk,print}=fromEngine('./migration_pipeline/utils/source_render_call_semantics.cjs');
const {key}=fromEngine('./migration_pipeline/utils/inline_identifier_recovery.cjs');
const plain=name=>typeof name==='string'&&/^[A-Za-z][A-Za-z0-9_]*$/.test(name)
  &&!['constructor','prototype','__proto__','toString','valueOf'].includes(name);
const own=(node,name)=>t.isMemberExpression(node)&&!node.computed&&t.isThisExpression(node.object)
  &&(!name||t.isIdentifier(node.property,{name}));
const rootField=node=>own(node)?node.property.name:t.isMemberExpression(node)?rootField(node.object):null;
const json=node=>t.isStringLiteral(node)||t.isNumericLiteral(node)||t.isBooleanLiteral(node)||t.isNullLiteral(node)
  ||t.isArrayExpression(node)&&node.elements.every(item=>item&&json(item))
  ||safe(node)&&node.properties.every(item=>t.isObjectProperty(item)&&plain(key(item))&&json(item.value));
const nativeCall=(node,namespace,method)=>t.isCallExpression(node)&&!node.optional
  &&t.isMemberExpression(node.callee)&&!node.callee.computed&&t.isIdentifier(node.callee.object,{name:namespace})
  &&t.isIdentifier(node.callee.property,{name:method});
const nativeEventScalar=(value,node)=>node&&['input','select','textarea','button'].includes(node.tag)&&t.isMemberExpression(value)&&!value.computed
  &&['value','checked'].includes(value.property.name)&&t.isMemberExpression(value.object)&&!value.object.computed
  &&['target','currentTarget'].includes(value.object.property.name)&&t.isIdentifier(value.object.object,{name:'$event'});
const token=node=>node.start+':'+node.end;
function nodes(root,visit){if(!root)return;visit(root);for(const child of root.children||[])nodes(child,visit);}

function analyze(vue){
  const result={contract:'source_internal_nested_own_data_key_domain_v38',source_sha256:createHash('sha256').update(vue).digest('hex'),
    scope:'source_internal_UI_and_explicit_source_calls_only',arbitrary_external_public_keys_proven:false,
    production_findings_changed:false,writers:[],findings:[],eligible:false};
  try{
    const sfc=parse(vue);if(sfc.errors.length||!sfc.descriptor.script||sfc.descriptor.scriptSetup||!sfc.descriptor.template)throw Error('source_sfc_unsupported');
    const ast=parser.parse(sfc.descriptor.script.content,{sourceType:'unambiguous'}),root=sourceParent(ast),methods=one(root,'methods')?.value;
    if(!safe(root)||!safe(methods)||['mixins','extends','setup','inject','render','renderError','directives'].some(name=>one(root,name)))throw Error('source_options_unproven');
    const paths=new Map();traverse(ast,{enter(p){paths.set(p.node,p);}});
    const rootPath=paths.get(root),program=rootPath.findParent(p=>p.isProgram());
    const inert=node=>json(node)||t.isFunctionExpression(node)||t.isArrowFunctionExpression(node)
      ||t.isTemplateLiteral(node)&&node.expressions.length===0
      ||t.isArrayExpression(node)&&node.elements.every(item=>item&&inert(item))
      ||safe(node)&&node.properties.every(prop=>t.isObjectMethod(prop)&&prop.kind==='method'||t.isObjectProperty(prop)&&inert(prop.value))
      ||t.isIdentifier(node)&&['Object','Array','String','Number','Boolean'].includes(node.name);
    // Extra top-level effects could mutate options or native JSON before mount.
    for(const statement of ast.program.body)if(!(t.isVariableDeclaration(statement,{kind:'const'})&&statement.declarations.every(item=>t.isIdentifier(item.id)&&inert(item.init)))
      &&!t.isFunctionDeclaration(statement)&&!t.isExportDefaultDeclaration(statement)
      &&!(t.isExpressionStatement(statement)&&t.isAssignmentExpression(statement.expression,{operator:'='})&&statement.expression.right===root))throw Error('source_top_level_effect_unproven');
    let reflective=false;
    const reflectiveKeys=new Set(['ownerDocument','__vueParentComponent','__vue__','__vue_app__','constructor','__proto__']);
    traverse(ast,{MemberExpression(p){const k=p.node.computed&&t.isStringLiteral(p.node.property)?p.node.property.value:!p.node.computed&&p.node.property.name;if(reflectiveKeys.has(k))reflective=true;}});
    traverse(ast,{ThisExpression(p){const member=p.parentPath;
      if(!member.isMemberExpression()&&!member.isOptionalMemberExpression()||member.node.object!==p.node||member.node.computed
        ||['$parent','$root','$refs','$options','$data','$el'].includes(member.node.property.name))reflective=true;
    }});
    if(reflective)throw Error('source_reflective_component_access');
    const allTemplateText=[sfc.descriptor.template.content,...ast.program.body.flatMap(statement=>t.isVariableDeclaration(statement)?statement.declarations:[])
      .map(declaration=>one(declaration.init,'template')?.value).filter(value=>t.isTemplateLiteral(value)&&!value.expressions.length).map(value=>value.quasis[0].value.cooked)];
    for(const text of allTemplateText)nodes(dom.parse(text),node=>{
      const expressions=node.type===1?(node.props||[]).filter(prop=>prop.type===7&&prop.exp).map(prop=>prop.exp.content):node.type===5?[node.content.content]:[];
      if(expressions.some(expression=>/(^|[^$\w])\$(?:parent|root|refs|options|data|el)\b/.test(expression)))reflective=true;
    });
    if(reflective)throw Error('source_reflective_component_access');
    const data=one(root,'data'),initial=t.isObjectMethod(data)&&!data.async&&!data.params.length&&data.body.body.length===1
      &&t.isReturnStatement(data.body.body[0])?data.body.body[0].argument:null;
    if(!safe(initial))throw Error('source_data_factory_unproven');
    const callable=entry=>{
      if(t.isObjectMethod(entry)&&entry.kind==='method')return paths.get(entry);
      if(!t.isObjectProperty(entry))return null;
      if(t.isFunctionExpression(entry.value))return paths.get(entry.value);
      if(!t.isIdentifier(entry.value))return null;
      const binding=paths.get(entry.value).scope.getBinding(entry.value.name),p=binding?.path;
      const fn=p?.isFunctionDeclaration()?p:p?.isVariableDeclarator()&&t.isFunctionExpression(p.node.init)?p.get('init'):null;
      if(!fn||!binding.constant||binding.referencePaths.some(ref=>ref.node!==entry.value))return null;
      return fn;
    };
    const rootFunctions=new Set(methods.properties.map(callable).filter(Boolean).map(p=>p.node));
    const lifecycle=new Set(['beforeCreate','created','beforeMount','mounted','beforeUpdate','updated','beforeUnmount','unmounted','beforeDestroy','destroyed','activated','deactivated','errorCaptured','provide','data']);
    const addCallback=prop=>{const fn=callable(prop);if(!fn)throw Error('source_callable_option_binding_unproven');rootFunctions.add(fn.node);};
    for(const prop of root.properties)if(t.isObjectMethod(prop)||lifecycle.has(key(prop)))addCallback(prop);
    const computed=one(root,'computed')?.value;
    if(computed){if(!safe(computed))throw Error('source_callable_option_binding_unproven');for(const prop of computed.properties){
      if(safe(prop.value))for(const accessor of prop.value.properties)addCallback(accessor);else addCallback(prop);
    }}
    const watched=one(root,'watch')?.value;
    if(watched){if(!safe(watched))throw Error('source_callable_option_binding_unproven');for(const prop of watched.properties){
      if(safe(prop.value))addCallback(one(prop.value,'handler'));else addCallback(prop);
    }}
    const areas=[root,...[...rootFunctions].filter(node=>!(node.start>=root.start&&node.end<=root.end))];
    const inArea=node=>areas.some(area=>node.start>=area.start&&node.end<=area.end);
    const lexicalOwner=p=>{let fn=p.getFunctionParent();while(fn?.isArrowFunctionExpression())fn=fn.getFunctionParent();return fn;};
    const rootTemplate=dom.parse(sfc.descriptor.template.content);
    const normalizeTag=name=>name.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase();
    const entryForTag=tag=>registered(ast,root,normalizeTag(tag),false);

    for(const entry of methods.properties){
      const fn=callable(entry),name=key(entry);if(!fn||fn.node.async||fn.node.generator||fn.node.params.length!==2||!fn.node.params.every(t.isIdentifier))continue;
      const dynamic=[];
      fn.traverse({AssignmentExpression(p){const left=p.node.left;if(p.node.operator==='='&&t.isMemberExpression(left)&&left.computed&&own(left.object)
        &&t.isIdentifier(left.property)&&p.get('left.property').scope.getBinding(left.property.name)===fn.scope.getBinding(fn.node.params[0].name))dynamic.push(p);}});
      if(dynamic.length!==1)continue;
      const assignment=dynamic[0],field=assignment.node.left.object.property.name,record=one(initial,field)?.value;
      const row={method:name,field,function_binding:{kind:fn.type,start:fn.node.start,end:fn.node.end},assignment:token(assignment.node),
        keys:[],sources:[],refusals:[],proven:false,public_api_equivalence:false};result.writers.push(row);
      const refusals=new Set(),fail=reason=>refusals.add(reason),keys=new Set();
      const ordinaryGlobals=new Set(['undefined','NaN','Infinity','Date','Math','JSON','Object','Array','String','Number','Boolean',
        'parseInt','parseFloat','isNaN','localStorage','setTimeout','clearTimeout','setInterval','clearInterval','Promise','confirm','alert','Blob','URL','document']);
      if(!fn.scope.getBinding(fn.node.params[0].name)?.constant)fail('key_parameter_reassigned');
      if(!plain(name)||!plain(field)||!safe(record)||!json(record)||one(methods,field)||one(one(root,'computed')?.value,field)
        ||one(one(root,'props')?.value,field)||one(root,'props')?.value?.elements?.some(item=>item?.value===field))fail('ordinary_own_data_root_unproven');
      if(one(initial,name)||one(one(root,'computed')?.value,name)||one(one(root,'props')?.value,name))fail('writer_instance_name_collision');
      const allowed=new Set((record?.properties||[]).filter(item=>t.isObjectProperty(item)&&plain(key(item))).map(key));
      const add=(value,source)=>{if(typeof value!=='string'||!allowed.has(value)||!plain(value))fail('key_not_declared_ordinary_own_data');else{keys.add(value);row.sources.push({...source,key:value});}};
      const literal=(p,seen=new Set())=>{
        if(p.isStringLiteral())return p.node.value;
        if(!p.isIdentifier())return null;
        const binding=p.scope.getBinding(p.node.name);
        if(!binding?.constant||binding.kind!=='const'||!binding.path.isVariableDeclarator()||seen.has(binding))return null;
        return literal(binding.path.get('init'),new Set([...seen,binding]));
      };
      const nativeJson=p=>nativeCall(p.node,'JSON','parse')&&p.node.arguments.length===1&&!t.isSpreadElement(p.node.arguments[0])&&!p.scope.getBinding('JSON');
      const ordinaryJson=(p,seen=new Set())=>{
        if(json(p.node)||nativeJson(p))return true;
        if(p.isMemberExpression()&&!p.node.computed&&t.isIdentifier(p.node.property)&&plain(p.node.property.name))return ordinaryJson(p.get('object'),seen);
        if(p.isIdentifier()){
          const binding=p.scope.getBinding(p.node.name);if(!binding?.constant||binding.kind!=='const'||!binding.path.isVariableDeclarator()||seen.has(binding))return false;
          return ordinaryJson(binding.path.get('init'),new Set([...seen,binding]));
        }return false;
      };
      const rootReplacement=p=>p.isObjectExpression()&&p.node.properties.some(item=>t.isSpreadElement(item)&&own(item.argument,field))
        &&p.get('properties').every(prop=>prop.isSpreadElement()?own(prop.node.argument,field)||ordinaryJson(prop.get('argument')):
          prop.isObjectProperty()&&!prop.node.computed&&plain(key(prop.node))&&ordinaryJson(prop.get('value')));
      const carrierSafe=(p,seen=new Set())=>{
        if(seen.has(p.node))return false;const next=new Set([...seen,p.node]),parent=p.parentPath;
        if(parent.isObjectProperty()&&parent.node.value===p.node)return carrierSafe(parent.parentPath,next);
        if(parent.isArrayExpression())return carrierSafe(parent,next);
        if(parent.isVariableDeclarator()&&parent.node.init===p.node&&t.isIdentifier(parent.node.id)){
          const binding=parent.scope.getBinding(parent.node.id.name);
          return !!binding?.constant&&binding.kind==='const'&&binding.referencePaths.length>0&&binding.referencePaths.every(ref=>carrierSafe(ref,next));
        }
        return parent.isCallExpression()&&parent.node.arguments[0]===p.node&&nativeCall(parent.node,'JSON','stringify')&&!parent.scope.getBinding('JSON')
          &&(parent.node.arguments.length===1||parent.node.arguments.length<=3&&t.isNullLiteral(parent.node.arguments[1])
            &&(!parent.node.arguments[2]||t.isStringLiteral(parent.node.arguments[2])||t.isNumericLiteral(parent.node.arguments[2])));
      };
      traverse(ast,{
        ReferencedIdentifier(p){if(!p.scope.getBinding(p.node.name)&&['eval','Function','Reflect','Proxy'].includes(p.node.name))fail('reflective_instance_access_unproven');
          const canonicalModule=p.node.name==='module'&&p.parentPath.isMemberExpression()&&p.parent.object===p.node
            &&!p.parent.computed&&t.isIdentifier(p.parent.property,{name:'exports'})&&p.parentPath.parentPath.isAssignmentExpression()
            &&p.parentPath.parent.right===root&&p.parentPath.parent.left===p.parent;
          if(!p.scope.getBinding(p.node.name)&&!ordinaryGlobals.has(p.node.name)&&!canonicalModule)fail('unknown_source_global_dependency');
          if(!p.scope.getBinding(p.node.name)&&p.node.name==='document'){
            const member=p.parentPath,call=member.parentPath;
            if(!member.isMemberExpression()||member.node.computed||!t.isIdentifier(member.node.property,{name:'createElement'})
              ||!call.isCallExpression()||call.node.callee!==member.node||call.node.arguments.length!==1||!t.isStringLiteral(call.node.arguments[0]))fail('source_DOM_instance_discovery_unproven');
          }
          if(!p.scope.getBinding(p.node.name)&&['JSON','Object'].includes(p.node.name)){
            const member=p.parentPath,call=member.parentPath;
            if(!member.isMemberExpression()||member.node.computed||member.node.object!==p.node||!call.isCallExpression()
              ||call.node.callee!==member.node||p.node.name==='JSON'&&!['parse','stringify'].includes(member.node.property.name))fail('native_namespace_escape_or_mutation');
          }
        },
        ThisExpression(p){if(!inArea(p.node))return;const member=p.parentPath;
          if(!member.isMemberExpression()&&!member.isOptionalMemberExpression()||member.node.object!==p.node){fail('parent_instance_escape');return;}
          if(member.node.computed){fail('parent_dynamic_instance_member');return;}
          if(member.node.property.name!==name)return;
          const call=member.parentPath,owner=lexicalOwner(member);
          if(!call.isCallExpression()||call.node.callee!==member.node||call.node.optional){fail('writer_reference_escape');return;}
          if(!owner||!rootFunctions.has(owner.node)){fail('unknown_writer_receiver');return;}
          if(call.node.arguments.length!==2||call.node.arguments.some(t.isSpreadElement)){fail('writer_call_arguments_unproven');return;}
          const value=literal(call.get('arguments.0'));if(value===null)fail('dynamic_source_call_key');else add(value,{kind:'source_script_literal',owner:key(owner.node)||'[bound function]',call:token(call.node)});
          if(!ordinaryJson(call.get('arguments.1')))fail('source_writer_value_outside_ordinary_JSON');
        },
        CallExpression(p){if(!inArea(p.node))return;const call=p.node;
          if(own(call.callee)&&!one(methods,call.callee.property.name))fail('unknown_parent_instance_call');
          if(t.isMemberExpression(call.callee)&&call.arguments.some(arg=>rootField(arg)===field)
            &&['defineProperty','defineProperties','setPrototypeOf','assign'].includes(call.callee.property.name))fail('state_descriptor_or_namespace_mutation');
        },
        UnaryExpression(p){if(inArea(p.node)&&p.node.operator==='delete'&&rootField(p.node.argument)===field)fail('state_property_deletion');},
        UpdateExpression(p){if(inArea(p.node)&&rootField(p.node.argument)===field&&!(t.isMemberExpression(p.node.argument)&&!p.node.argument.computed&&own(p.node.argument.object,field)))fail('state_shape_update_unproven');},
        AssignmentExpression(p){if(!inArea(p.node))return;const left=p.node.left;
          let namespace=left;while(t.isMemberExpression(namespace))namespace=namespace.object;
          if(t.isIdentifier(namespace)&&['JSON','Object'].includes(namespace.name)&&!p.scope.getBinding(namespace.name))fail('native_namespace_escape_or_mutation');
          if(own(left,name))fail('writer_reassignment');
          if(rootField(left)!==field||p.node===assignment.node)return;
          if(own(left,field)){if(p.node.operator!=='='||!rootReplacement(p.get('right')))fail('state_root_replacement_unproven');return;}
          if(t.isMemberExpression(left)&&own(left.object,field)&&!left.computed&&allowed.has(left.property.name))return;
          fail('other_dynamic_or_nested_state_write');
        },
        MemberExpression(p){if(!inArea(p.node)||!own(p.node,field))return;const parent=p.parentPath;
          if(parent.isMemberExpression()&&parent.node.object===p.node||parent.isAssignmentExpression()&&parent.node.left===p.node)return;
          if(parent.isSpreadElement()&&parent.parentPath.isObjectExpression())return;
          if(carrierSafe(p))return;
          fail('state_record_alias_escape');
        }
      });

      const templateExpression=(text,visit)=>{try{const expression=parser.parseExpression(text),tree=t.file(t.program([t.expressionStatement(expression)]));traverse(tree,visit);}catch(_){fail('template_expression_unproven');}};
      const aliases=(node,sensitive)=>{
        for(const prop of node.props||[])if(prop.type===7&&prop.name==='for'){
          const parts=prop.exp?.content?.match(/^\s*(.*?)\s+(?:in|of)\s+/);if(!parts){fail('template_loop_binding_unproven');continue;}
          const names=parts[1].replace(/^\s*\(|\)\s*$/g,'').split(',').map(item=>item.trim());
          if(names.some(value=>!/^[$A-Za-z_][$\w]*$/.test(value)||sensitive.has(value)))fail('template_local_binding_collision');
        }
        if((node.props||[]).some(prop=>prop.type===7&&prop.name==='slot'))fail('template_slot_binding_unproven');
      };
      const childProof=(registration,event,propName)=>{
        const child=registration.object,childMethods=one(child,'methods')?.value,emits=one(child,'emits')?.value;
        if(['mixins','extends','setup','inject','components','render','renderError','directives'].some(value=>one(child,value)))return fail('child_runtime_extension');
        for(const prop of [...child.properties,...(childMethods?.properties||[]),...(one(child,'computed')?.value?.properties||[])]){
          if(t.isObjectProperty(prop)&&t.isIdentifier(prop.value)&&(lifecycle.has(key(prop))||childMethods?.properties.includes(prop)
            ||one(child,'computed')?.value?.properties.includes(prop)))fail('child_external_callable_binding_unproven');
        }
        const childData=one(child,'data'),childInitial=t.isObjectMethod(childData)&&childData.body.body.length===1
          &&t.isReturnStatement(childData.body.body[0])?childData.body.body[0].argument:null;
        if(one(childMethods,'$emit')||one(one(child,'computed')?.value,'$emit')||one(childInitial,'$emit')
          ||one(child,'props')?.value?.elements?.some(item=>item?.value==='$emit'))fail('child_emit_instance_name_collision');
        if(event!==null&&(!t.isArrayExpression(emits)||emits.elements.some(value=>!t.isStringLiteral(value))||!emits.elements.some(value=>value.value===event)))return fail('child_event_declaration_unproven');
        const childTemplate=one(child,'template')?.value;
        if(!t.isTemplateLiteral(childTemplate)||childTemplate.expressions.length||childTemplate.quasis[0].value.raw.includes('\\'))return fail('child_literal_template_unproven');
        const captureEmit=(call,origin,nativeNode=null)=>{
          if(call.optional||call.arguments.some(t.isSpreadElement)||!t.isStringLiteral(call.arguments[0]))return fail('dynamic_emitted_event');
          if(event===null||call.arguments[0].value!==event)return;
          if(call.arguments.length!==3||!t.isStringLiteral(call.arguments[1]))return fail('dynamic_emitted_key_or_forwarding');
          const payload=call.arguments[2];
          const nativeScalar=nativeEventScalar(payload,nativeNode);
          if(!json(payload)&&!nativeScalar)return fail('child_emitted_value_outside_ordinary_JSON');
          add(call.arguments[1].value,{kind:origin,event,component_binding:registration.name,component_start:child.start});
        };
        const childIn=node=>node.start>=child.start&&node.end<=child.end;
        traverse(ast,{
          ThisExpression(p){if(!childIn(p.node))return;const member=p.parentPath;
            if(!member.isMemberExpression()||member.node.object!==p.node||member.node.computed){fail('child_instance_escape_or_dynamic_member');return;}
            if(member.node.property.name==='$emit'){
              const call=member.parentPath;if(!call.isCallExpression()||call.node.callee!==member.node)return fail('child_emit_reference_escape');
              captureEmit(call.node,'child_script_literal_emit');
            }
          },
          CallExpression(p){if(!childIn(p.node))return;if(own(p.node.callee)&&p.node.callee.property.name!=='$emit'&&!one(childMethods,p.node.callee.property.name))fail('unknown_child_instance_call');},
          AssignmentExpression(p){if(childIn(p.node)&&rootField(p.node.left)===propName)fail('child_mutates_parent_record');},
          UpdateExpression(p){if(childIn(p.node)&&rootField(p.node.argument)===propName)fail('child_mutates_parent_record');},
          UnaryExpression(p){if(childIn(p.node)&&p.node.operator==='delete'&&rootField(p.node.argument)===propName)fail('child_mutates_parent_record');},
          MemberExpression(p){if(childIn(p.node)&&own(p.node,propName)&&!(p.parentPath.isMemberExpression()&&p.parent.object===p.node))fail('child_parent_record_escape');}
        });
        const childAst=dom.parse(childTemplate.quasis[0].value.cooked);
        nodes(childAst,node=>{
          if(node.type===1){aliases(node,new Set(['$emit','$event',propName]));for(const prop of node.props||[]){
            if(prop.type!==7)continue;
            if((prop.name==='on'&&!prop.arg)||(prop.name==='on'&&!prop.arg.isStatic))fail('child_dynamic_event_binding');
            if(prop.name==='model'&&prop.exp?.content.includes(propName))fail('child_mutates_parent_record');
            if(!prop.exp?.content||prop.name==='for')continue;
            const native=node.tagType===0;
            templateExpression(prop.exp.content,{
              ReferencedIdentifier(p){
                if(p.node.name===propName&&!(p.parentPath.isMemberExpression()&&p.parent.object===p.node))fail('child_parent_record_template_escape');
                if(p.node.name!=='$emit')return;const call=p.parentPath;
                if(prop.name!=='on'||!native||!call.isCallExpression()||call.node.callee!==p.node||call.node!==call.findParent(q=>q.isExpressionStatement())?.node.expression){fail('child_emit_escape_or_non_native_origin');return;}
                captureEmit(call.node,'child_native_UI_literal_emit',node);
              },
              AssignmentExpression(p){let left=p.node.left;while(t.isMemberExpression(left))left=left.object;if(t.isIdentifier(left,{name:propName}))fail('child_mutates_parent_record');},
              UnaryExpression(p){if(p.node.operator==='delete')fail('child_template_delete_unproven');}
            });
          }}
          if(node.type===5&&/\$emit\b/.test(node.content.content))fail('child_emit_template_escape');
        });
      };

      let UIEntries=0;
      nodes(rootTemplate,node=>{
        if(node.type===1){aliases(node,new Set([name,field,'$event']));for(const prop of node.props||[]){
          if(prop.type!==7)continue;
          if(prop.name==='on'&&(!prop.arg||!prop.arg.isStatic))fail('parent_dynamic_event_binding');
          if(prop.name==='bind'&&!prop.arg)fail('parent_binding_spread_unproven');
          if(!prop.exp?.content||prop.name==='for')continue;
          const text=prop.exp.content;
          templateExpression(text,{
            ReferencedIdentifier(p){
              if(p.node.name===name){
                if(prop.name!=='on'){fail('writer_template_reference_escape');return;}
                if(prop.modifiers?.length){fail('writer_event_modifiers_unproven');return;}
                const event=prop.arg?.content;if(!event||!prop.arg.isStatic){fail('parent_dynamic_event_binding');return;}
                if(p.parentPath.isExpressionStatement()){
                  const registration=entryForTag(node.tag);if(!registration){fail('implicit_native_or_unknown_event_key');return;}
                  const binding=(node.props||[]).filter(item=>item.type===7&&item.name==='bind'&&item.arg?.isStatic&&item.exp?.content===field);
                  if(binding.length!==1){fail('watched_record_prop_binding_unproven');return;}
                  UIEntries++;childProof(registration,event,binding[0].arg.content);
                }else if(p.parentPath.isCallExpression()&&p.parent.callee===p.node&&p.parent.arguments.length===2&&!p.parent.optional
                  &&t.isStringLiteral(p.parent.arguments[0])&&p.parentPath.parentPath.isExpressionStatement()){
                  if(!json(p.parent.arguments[1])&&!nativeEventScalar(p.parent.arguments[1],node))fail('parent_UI_writer_value_outside_ordinary_JSON');
                  UIEntries++;add(p.parent.arguments[0].value,{kind:'parent_UI_explicit_literal_call',event,tag:node.tag});
                }else fail('dynamic_template_forwarding_or_writer_escape');
              }
              if(p.node.name===field&&!(p.parentPath.isMemberExpression()&&p.parent.object===p.node)){
                if(!p.parentPath.isExpressionStatement()){fail('state_template_reference_escape');return;}
                if(prop.name!=='bind'||!prop.arg?.isStatic){fail('state_template_escape');return;}
                const registration=entryForTag(node.tag);if(!registration)fail('state_prop_consumer_unproven');
                else childProof(registration,null,prop.arg.content);
              }
            },
            AssignmentExpression(p){let left=p.node.left;if(t.isIdentifier(left,{name:field}))fail('state_template_root_replacement');
              if(t.isMemberExpression(left)&&t.isIdentifier(left.object,{name:field})&&(left.computed||!allowed.has(left.property.name)))fail('state_template_dynamic_write');},
            UnaryExpression(p){if(p.node.operator==='delete')fail('parent_template_delete_unproven');}
          });
        }}
        if(node.type===5)templateExpression(node.content.content,{ReferencedIdentifier(p){if(p.node.name===name)fail('writer_interpolation_escape');if(p.node.name===field&&p.parentPath.isExpressionStatement())fail('state_template_escape');}});
      });
      if(!UIEntries)fail('no_proven_reachable_UI_entry');
      if(!row.sources.some(source=>source.kind==='child_native_UI_literal_emit'||source.kind==='parent_UI_explicit_literal_call'))fail('no_proven_native_UI_origin');
      row.keys=[...keys].sort();row.refusals=[...refusals].sort();row.proven=refusals.size===0&&keys.size>0;
      row.ui_entries=UIEntries;row.shape_proof={initial_own_data_keys:[...allowed].sort(),root_replacements:'ordinary_JSON_object_spread_retains_own_data_keys',
        aliases:'source_record_escapes_refused',deletions:'refused',prototype_and_descriptor_mutation:'refused'};
    }
    const covered=new Set(result.writers.filter(row=>row.proven).map(row=>row.assignment));
    const objectRoots=new Set(initial.properties.filter(prop=>safe(prop.value)).map(key));
    const uncovered=[];
    traverse(ast,{enter(p){const node=p.node;if(!inArea(node))return;
      const left=t.isAssignmentExpression(node)?node.left:t.isUpdateExpression(node)?node.argument:
        t.isUnaryExpression(node,{operator:'delete'})?node.argument:null;
      if(!left||!objectRoots.has(rootField(left)))return;
      let dynamic=t.isUnaryExpression(node,{operator:'delete'});
      walk(left,part=>{if(t.isMemberExpression(part)&&part.computed&&!t.isStringLiteral(part.property)&&!t.isNumericLiteral(part.property))dynamic=true;});
      if(dynamic&&!covered.has(token(node)))uncovered.push({node:token(node),field:rootField(left),operation:node.type});
    }});
    result.uncovered_dynamic_writes=uncovered;
    if(uncovered.length)result.findings.push({reason:'source_dynamic_assignments_not_covered'});
    result.eligible=result.writers.length>0&&result.writers.every(row=>row.proven)&&uncovered.length===0;
    result.integration={covered_assignments:result.writers.filter(row=>row.proven).map(row=>({assignment:row.assignment,method:row.method,field:row.field,keys:row.keys})),
      may_discharge:'only the exact source computed assignment key-domain boundary after source hash and function binding match',
      does_not_discharge:['source_parent_watch_exception_policy_unproven','source_parent_watch_not_landed','target_full_writer_body_equivalence','same_value_and_notification_semantics','record_or_child_identity']};
  }catch(error){result.findings.push({reason:error.message});result.eligible=false;}
  return result;
}
module.exports={analyze};
if(require.main===module){const input=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(analyze(input.vue),null,2));}


