'use strict';
// Automatic SOURCE read plans + fresh TARGET render-DAG bindings. This does not
// emit a component, execute user code in Node or authorize diagnostic removal.
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),crypto=require('node:crypto'),
  engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json')),
  profileAnchor=path.join(__dirname,'v80_source_template_dependencies_stage.cjs'),
  graphAnchor=path.join(__dirname,'../migration_system/engine/migration_pipeline/utils/source_render_dependency_semantics.cjs');
function replaceOnce(text,from,to){if(text.split(from).length!==2)throw Error('source_profile_library_anchor_changed');return text.replace(from,to)}
let profileText=fs.readFileSync(profileAnchor,'utf8')
profileText=replaceOnce(profileText,'function compileProfiles(source){','function compileProfiles(source,capabilities){')
profileText=replaceOnce(profileText,'const helpers=new Set();','const helpers=new Set(),capability=capabilities[owner.path]??{computed:{},methods:{}};')
profileText=replaceOnce(profileText,"if(h.one(computed,n.name))throw Error('computed_invalidation_contract_required:'+n.name);",
  "if(h.one(computed,n.name)){if(capability.computed[n.name]?.eligible)return ['root',n.name];throw Error('computed_invalidation_contract_required:'+n.name);}")
profileText=replaceOnce(profileText,"if(t.isIdentifier(c)&&pureInputHelper(c.name)){",`if(t.isIdentifier(c)&&capability.methods[c.name]?.eligible){
              if(needed)throw Error('source_control_call_observer_unproven:'+c.name);
              return ['deferred',c.name,n.arguments.map(a=>expression(a,locals,false))];
            }
            if(t.isIdentifier(c)&&pureInputHelper(c.name)){`)
profileText=replaceOnce(profileText,"return ['binary',n.operator,expression(n.left,locals),expression(n.right,locals)];",
  "return ['binary',n.operator,expression(n.left,locals,needed),expression(n.right,locals,needed)];")
profileText=replaceOnce(profileText,"return ['unary',n.operator,expression(n.argument,locals)];",
  "return ['unary',n.operator,expression(n.argument,locals,needed)];")
profileText=replaceOnce(profileText,"n.expressions.map(e=>expression(e,locals))];",
  "n.expressions.map(e=>expression(e,locals,needed))];")
const profileModule=new Module(profileAnchor+'.v98',module);profileModule.filename=profileAnchor;profileModule.paths=Module._nodeModulePaths(path.dirname(profileAnchor));
profileModule._compile(profileText,profileAnchor)
let graphText=fs.readFileSync(graphAnchor,'utf8')
graphText=replaceOnce(graphText,'const publicCall=privateCall.callee.name===name;',
  'const actualTargetName=privateCall.callee.name,publicCall=actualTargetName===name;')
graphText=replaceOnce(graphText,"proof:'exact_explicit_graph_and_template_dependencies',explicit:true,preexisting_public_call:publicCall",
  "proof:'exact_explicit_graph_and_template_dependencies',explicit:true,target_method:actualTargetName,preexisting_public_call:publicCall")
graphText=replaceOnce(graphText,'module.exports={run};','module.exports={run,runScope};')
const graphModule=new Module(graphAnchor+'.v98',module);graphModule.filename=graphAnchor;graphModule.paths=Module._nodeModulePaths(path.dirname(graphAnchor));
graphModule._compile(graphText,graphAnchor)
function compile(source,code){
  const result={eligible:false,owners:[],production_admission:false,whole_artifact_proven:false,source_or_target_rewritten:false}
  try{
    const {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),traverse=engine('@babel/traverse').default,
      h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{key,parentOf}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
      a=parse(source),b=parse(code)
    if(a.errors.length||b.errors.length||!a.descriptor.script||!b.descriptor.script||a.descriptor.scriptSetup||b.descriptor.scriptSetup)
      throw Error('ordinary_owner_sfc_pair_required')
    const sa=parser.parse(a.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(b.descriptor.script.content,{sourceType:'unambiguous'}),
      queue=[{source:h.sourceParent(sa),target:parentOf(ta),route:[],path:'parent'}],capabilities={},seen=new Set(),
      getterPlan=require('./v97_owner_readonly_plan_stage.cjs').plan,
      methodPlan=require('./v93_readonly_render_method_stage.cjs').compileReadonlyMethod
    const intrinsics=new Set(['Date','Math','Array','Object','Number','String','Boolean','JSON'])
    for(const ast of [sa,ta]){
      let moduleReferences=0,exportsEscape=false
      traverse(ast,{ReferencedIdentifier(p){
        if(p.node.name==='module'&&!p.scope.getBinding('module'))moduleReferences++
        if(p.node.name==='exports'&&!p.scope.getBinding('exports'))exportsEscape=true
      },Program(p){
      if([...intrinsics].some(name=>p.scope.hasOwnBinding(name)))throw Error('source_profile_intrinsic_binding_unproven')
    },AssignmentExpression(p){checkNative(p.node.left)},UpdateExpression(p){checkNative(p.node.argument)},
      UnaryExpression(p){if(p.node.operator==='delete')checkNative(p.node.argument)}})
      const esm=ast.program.body.some(t.isExportDefaultDeclaration)
      if(exportsEscape||moduleReferences!==(esm?0:1))throw Error('source_profile_export_namespace_escape_unproven')
    }
    function checkNative(node){while(t.isMemberExpression(node))node=node.object
      if(t.isIdentifier(node)&&intrinsics.has(node.name))throw Error('source_profile_native_mutation_unproven')}
    const canonical=node=>{
      const cloned=t.cloneNode(node,true),file=t.file(t.program([t.expressionStatement(t.objectExpression([cloned]))])),bindings=[],names=new Set()
      traverse(file,{Identifier(p){names.add(p.node.name)},BindingIdentifier(p){const binding=p.scope.getBinding(p.node.name);if(binding&&!bindings.includes(binding))bindings.push(binding)}})
      let prefix='__sourceInputAlpha';while([...names].some(name=>name.startsWith(prefix)))prefix+='_'
      for(const [index,binding]of bindings.entries())binding.scope.rename(binding.identifier.name,prefix+index)
      return h.print(h.clean(file.program.body[0].expression.properties[0]))
    }
    for(const owner of queue){
      if(!h.safe(owner.source)||!h.safe(owner.target)||seen.has(owner.source))throw Error('unique_registered_owner_pair_required')
      seen.add(owner.source)
      const fields=h.declared(owner.source,true),computed=h.one(owner.source,'computed')?.value,
        methods=h.one(owner.source,'methods')?.value,cap={computed:{},methods:{},input_helpers:{}},
        graph=graphModule.exports.runScope({vue:source,code,repair:false},owner.route)
      if([...fields].some(name=>['Math','Date','Number','String','Boolean','undefined','NaN','Infinity'].includes(name)))
        throw Error('source_template_global_field_collision_unproven')
      for(const getter of computed?.properties??[]){const name=key(getter);cap.computed[name]=getterPlan(source,code,name,owner.route)}
      for(const sourceMethod of methods?.properties??[]){
        const name=key(sourceMethod),bindings=graph.proofs.filter(p=>p.root===name&&p.explicit===true&&p.target_method),
          callback=bindings.length?methodPlan({source,code,name,route:owner.route}):null,
          target=h.one(owner.target,name)
        if(callback?.eligible){cap.methods[name]={...callback,target_methods:[...new Set(bindings.map(p=>p.target_method))],
            bindings:bindings.map(p=>p.binding),fresh_target_render_graph_verified:true,
            callback_source_sha256:crypto.createHash('sha256').update(callback.callback).digest('hex')};continue}
        if(t.isObjectMethod(sourceMethod)&&t.isObjectMethod(target)&&sourceMethod.kind==='method'&&target.kind==='method'
          &&sourceMethod.params.length===target.params.length&&sourceMethod.params.every(t.isIdentifier)&&target.params.every(t.isIdentifier)){
          cap.input_helpers[name]={target_body_equal:canonical(sourceMethod)===canonical(target)}
        }
      }
      capabilities[owner.path]=cap
      const registry=h.one(owner.source,'components')?.value
      if(h.safe(registry))for(const reg of registry.properties){const tag=key(reg).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),
        x=h.registered(sa,owner.source,tag,false),y=h.registered(ta,owner.target,tag,true)
        if(!x||!y)throw Error('source_target_registered_owner_pair_missing')
        queue.push({source:x.object,target:y.object,route:[...owner.route,tag],path:owner.path+'.components.'+tag})
      }
    }
    const profiles=profileModule.exports.compileProfiles(source,capabilities)
    if(profiles.error)throw Error(profiles.error)
    for(const profile of profiles.owners){const cap=capabilities[profile.path]
      if(profile.eligible){
        const missing=Object.entries(cap.computed).find(([,item])=>!item.eligible)
        if(missing){profile.eligible=false;profile.reason='complete_owner_getter_cache_required:'+missing[0]}
        for(const name of profile.input_only_helpers??[])if(!cap.input_helpers[name]?.target_body_equal){
          profile.eligible=false;profile.reason='input_only_target_body_match_required:'+name;break
        }
      }
      result.owners.push({...profile,computed:cap.computed,methods:cap.methods,
        scope:'source_internal_ordinary_identity_reads_with_closed_getter_cache_and_fresh_render_dags',
        renderer_callback_composition_proven:false,target_template_equivalence_proven:false})
    }
    return {...result,eligible:result.owners.length>0&&result.owners.every(owner=>owner.eligible),
      source_sha256:crypto.createHash('sha256').update(source).digest('hex'),
      target_sha256:crypto.createHash('sha256').update(code).digest('hex')}
  }catch(error){return {...result,error:error.message}}
}
exports.compile=compile
if(require.main===module){const input=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(compile(input.source,input.code)))}
