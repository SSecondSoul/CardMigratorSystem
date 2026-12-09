'use strict';
const {literalBindingPlan}=require('./v66_literal_prop_style_stage.cjs');
const {createRequire}=require('node:module'),path=require('node:path');
const engine=createRequire(path.join(__dirname,'../migration_system/engine/package.json'));
exports.run=function(input){
  const {source,code}=input,result={code,changes:[],findings:[],proofs:[],reviews:[],production_admission:false};
  if(typeof source!=='string'||typeof code!=='string')return {...result,error:'invalid_source_literal_binding_input'};
  const marker=code.includes('__sourcePrimitiveRenderArtifact_v58')||code.includes('__sourcePrimitiveWatch_')||code.includes('createOwnedPrimitiveRenderQueue');
  const owned=engine('./migration_pipeline/utils/source_owned_primitive_watch.cjs');
  let projection=code;
  if(marker){const checked=owned.inspectOwnedPrimitive(source,code,engine);
    if(!checked.landed){result.reviews.push({reason:'unproven_owned_artifact_not_rewritten:'+checked.reason});return result;}
    projection=checked.projection;
  }
  const plan=literalBindingPlan(source,projection,engine);
  if(plan.error)return {...result,error:plan.error};
  const messages={
    source_literal_component_prop_type_not_landed:'Source numeric/boolean child binding was emitted as a string; preserve its typed one-way value.',
    source_untyped_component_prop_constraint_not_landed:'Source array-form props are untyped; the Target introduced a restrictive type not declared by Source.',
    source_color_style_binding_not_landed:'Source single-property color binding became malformed San interpolation; the exact Source operand must remain reactive.',
  };
  result.findings=plan.findings.map(p=>({...p,severity:'error',message:messages[p.code]}));
  result.proofs=plan.proofs.map(p=>({...p,owned_runtime_projection_proven:marker}));
  result.reviews.push(...plan.reviews);
  if(!input.repair||plan.code===projection)return result;
  if(marker){const rebuilt=owned.compileOwnedPrimitive(source,plan.code,engine);
    if(!rebuilt.eligible){result.reviews.push({reason:'owned_artifact_rebuild_declined:'+rebuilt.reason});return result;}
    const checked=owned.inspectOwnedPrimitive(source,rebuilt.code,engine);
    if(!checked.landed){result.reviews.push({reason:'rebuilt_artifact_not_verified:'+checked.reason});return result;}
    result.code=rebuilt.code;
  }else result.code=plan.code;
  result.changes.push('source_owned_literal_prop_and_color_binding_v68');
  return result;
};
if(require.main===module){try{process.stdout.write(JSON.stringify(exports.run(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));}
catch(e){process.stdout.write(JSON.stringify({error:e.message}));}}
