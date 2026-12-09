'use strict';
// Emit read-only runtime specifications from AST-derived owner metadata. This is
// not a Source->San component compiler and does not supply any mutation waiver.
const path=require('node:path'),engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json'));
function build(source,code){
  const output={eligible:false,production_admission:false,owners:[],code_unchanged:true,
    source_mutation_contract_proven:false,source_lifecycle_contract_proven:false};
  try{
    const compiled=require('./v98_source_owner_profiles_stage.cjs').compile(source,code)
    if(!compiled.eligible)throw Error(compiled.error??compiled.owners.find(owner=>!owner.eligible)?.reason??'closed_source_profiles_required')
    let evaluateName='__sourceIdentityProfile_'+compiled.source_sha256.slice(0,14)
    while((source+code).includes(evaluateName))evaluateName+='_'
    const {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),
      h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
      ast=parser.parse(parse(source).descriptor.script.content,{sourceType:'unambiguous'}),queue=[{object:h.sourceParent(ast),path:'parent'}]
    for(const owner of queue){
      const profile=compiled.owners.find(item=>item.path===owner.path),factory=h.one(owner.object,'data'),owned=[]
      if(factory){
        if(!t.isObjectMethod(factory)||factory.async||factory.generator||factory.params.length||factory.body.body.length!==1
          ||!t.isReturnStatement(factory.body.body[0])||!h.safe(factory.body.body[0].argument))throw Error('source_owned_data_factory_projection_required')
        for(const item of factory.body.body[0].argument.properties)owned.push(key(item))
      }
      const computed=Object.entries(profile.computed).map(([name,plan])=>JSON.stringify(name)+':('+plan.callback+')'),methods=[],renderers=[],seen=new Set()
      for(const [name,plan]of Object.entries(profile.methods)){
        methods.push(JSON.stringify(name)+':('+plan.callback+')')
        for(const target of plan.target_methods){
          if(seen.has(target))throw Error('source_profile_ambiguous_render_receiver')
          seen.add(target);renderers.push(JSON.stringify(target)+':{arity:'+plan.parameters.length+',run:('+plan.callback+')}')
        }
      }
      const spec='{fields:'+JSON.stringify(profile.fields)+',owned_fields:'+JSON.stringify(owned)+',computed:{'+computed.join(',')+'},renderer_methods:{'+renderers.join(',')+'},'
        +'observe(context){'+evaluateName+'(context,'+JSON.stringify(profile.plan)+',{'+methods.join(',')+'},{defer_methods:true})}}'
      output.owners.push({path:owner.path,spec,fields:profile.fields,owned_fields:owned,renderer_methods:[...seen],
        source_target_template_equivalence_proven:false,source_mutation_contract_proven:false})
      const registry=h.one(owner.object,'components')?.value
      if(h.safe(registry))for(const item of registry.properties){const tag=key(item).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),child=h.registered(ast,owner.object,tag,false)
        if(!child)throw Error('source_profile_registered_owner_missing');queue.push({object:child.object,path:owner.path+'.components.'+tag})}
    }
    return {...output,eligible:true,evaluate_name:evaluateName,source_sha256:compiled.source_sha256,target_sha256:compiled.target_sha256}
  }catch(error){return {...output,error:error.message}}
}
exports.build=build
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(build(input.source,input.code)))}
