// No user-supplied component field list. Dependency shape comes from Source;
// callbacks/writers and all emitted conditions still come from exact AST proof.
import {rootRenderDependencies} from './v56_root_render_dependencies_stage.mjs'
import {primitiveRenderPlan} from './v55_primitive_watch_render_emitter_stage.mjs'

export function automaticPrimitivePlan(source,code,require){
  const dependencies=rootRenderDependencies(source,code,require)
  if(!dependencies.eligible)return {eligible:false,edits:[],production_admission:false,reason:dependencies.reason,dependencies}
  if(!dependencies.ordinary_json_readonly_computed_graph_proven)return {
    eligible:false,edits:[],production_admission:false,reason:'source_readonly_computed_graph_unproven',dependencies}
  const plan=primitiveRenderPlan(source,code,{renderFields:dependencies.render_fields},require)
  return {...plan,dependencies,full_source_render_dependency_shape_proven:true,
    production_admission:false,full_computed_totality_proven:false,artifact_reentry_proven:false,
    user_component_configuration_required:false}
}
