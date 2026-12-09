'use strict';
// Analysis-only representation of VERIFIED owned callbacks for the existing
// pure factory/first-prop analyzer. It is never executed, emitted as San output,
// or used as evidence that synchronous native watchers equal the owner queue.
const path=require('node:path'),engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json')),
  {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),generate=engine('@babel/generator').default,
  h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
  artifact=engine('./migration_pipeline/utils/owners/artifact.cjs'),{inspection}=engine('./migration_pipeline/utils/owners/plans/writer-plan.cjs');
function run(source,code){
  const owned=artifact.inspect(source,code);
  if(!owned.landed)return {eligible:false,code,reason:owned.reason};
  try{
    const s=parse(source).descriptor,d=parse(owned.projection).descriptor,sa=parser.parse(s.script.content,{sourceType:'unambiguous'}),
      ast=parser.parse(d.script.content,{sourceType:'unambiguous'}),queue=[[h.sourceParent(sa),parentOf(ast),'parent']],rows=[];
    for(const [src,dst,route]of queue){
      const fields=h.declared(src,true),state=h.one(src,'data')?.body?.body?.[0]?.argument,
        ownedFields=(state?.properties??[]).map(key),watch=h.one(src,'watch')?.value;
      if(watch){
        let hook=h.one(dst,'inited');
        if(!hook){hook=t.objectMethod('method',t.identifier('inited'),[],t.blockStatement([]));dst.properties.push(hook);}
        if(!t.isObjectMethod(hook))throw Error('initialization_projection_inited_method_required');
        for(const item of watch.properties){
          const field=key(item),handler=t.isObjectMethod(item)?item:h.one(item.value,'handler');
          if(!owned.owner_contracts.find(owner=>owner.path===route)?.default_watch_fields.includes(field))
            throw Error('initialization_projection_callback_not_bound');
          const lower=inspection.lower(handler,fields,ownedFields,'__projectionOnlyWriter'),args=lower.method.params.map(p=>t.cloneNode(p,true));
          let callbackBody=lower.method.body;
          if(args.length===1){
            let label='__sourceChildChange';while(args.some(p=>p.name===label))label+='_';args.push(t.identifier(label));
            const guard=parser.parseExpression(label+'.change.expr.paths.length===1');
            callbackBody=t.blockStatement([t.ifStatement(guard,callbackBody)]);
          }
          hook.body.body.push(t.expressionStatement(t.callExpression(t.memberExpression(t.thisExpression(),t.identifier('watch')),
            [t.stringLiteral(field),t.arrowFunctionExpression(args,callbackBody)])));
          rows.push({owner:route,field,analysis_only:true});
        }
      }
      const registry=h.one(src,'components')?.value;
      for(const entry of registry?.properties??[]){const tag=key(entry).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),a=h.registered(sa,src,tag,false),b=h.registered(ast,dst,tag,true);
        if(!a||!b)throw Error('initialization_projection_registered_pair_required');queue.push([a.object,b.object,route+'.components.'+tag]);}
    }
    const script=generate(ast,{comments:false}).code;
    return {eligible:true,code,projection:owned.projection.slice(0,d.script.loc.start.offset)+script+owned.projection.slice(d.script.loc.end.offset),
      callbacks:rows,only_pure_factory_and_first_prop_analysis:true,watch_runtime_equivalence_claim:false,production_admission:false};
  }catch(error){return {eligible:false,code,reason:error.message};}
}
exports.run=run;
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(run(input.source,input.code)));}
