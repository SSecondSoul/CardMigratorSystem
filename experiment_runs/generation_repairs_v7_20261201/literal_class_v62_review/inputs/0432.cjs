// Shared production proof: repair, caller ownership and lifecycle projections
// must all recognize the same source-derived complete scheduler and cleanup.
const queue=require('./source_shallow_watch_group_semantics.cjs')(require);
const planner=require('./source_shallow_watch_plan_semantics.cjs')(require,queue);
const t=require('@babel/types');
const one=(o,name)=>o?.properties?.find(p=>!p.computed&&(p.key?.name??p.key?.value)===name);
function inspect(source,code,ast,parent){
  const proof=planner.plan(source,code,false);
  if(!proof.eligible||!proof.existing_generated_group)return null;
  const init=one(parent,'inited'),disposed=one(parent,'disposed'),block=init?.body.body[0],cleanup=disposed?.body.body[0];
  if(!t.isBlockStatement(block)||!cleanup)return null;
  const declaration=block.body.find(s=>t.isVariableDeclaration(s)&&s.declarations.some(d=>t.isIdentifier(d.id,{name:'handlers'}))),
    handlers=declaration?.declarations.find(d=>d.id.name==='handlers')?.init?.elements;
  if(!handlers||handlers.length!==proof.source_watch_fields.length)return null;
  const registrations=block.body.filter(s=>t.isExpressionStatement(s)&&t.isCallExpression(s.expression)
    &&t.isMemberExpression(s.expression.callee)&&t.isThisExpression(s.expression.callee.object)
    &&t.isIdentifier(s.expression.callee.property,{name:'watch'}));
  if(registrations.length!==handlers.length)return null;
  return {proof,block,cleanup,init,disposed,registrations,handlers:handlers.map((fn,i)=>({
    field:proof.source_watch_fields[i],fn,payloadBody:{...fn.body,body:fn.body.body.slice(3)}}))};
}
module.exports={plan:planner.plan,inspect,marker:queue.MARK};
