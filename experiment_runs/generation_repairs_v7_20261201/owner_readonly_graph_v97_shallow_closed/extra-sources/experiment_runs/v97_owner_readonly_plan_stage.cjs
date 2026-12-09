'use strict';
// Reuse the existing full Source/Target readonly graph checker. Staging exports
// only an observation capability, not a component or a diagnostic waiver.
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),
  engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json')),
  anchor=path.join(__dirname,'../migration_system/engine/migration_pipeline/utils/source_existing_computed_semantics.cjs');
const marker='verify(sourceGetter,\'getter\');if(!helpers.size&&!mapOmission&&!marked)continue;',
  query="'toFixed','toString','trim','toLowerCase','toUpperCase'";
let library=fs.readFileSync(anchor,'utf8');
const normalizedReturn='return root.node;';
if(library.split(marker).length!==2||library.split(query).length!==2||library.split(normalizedReturn).length!==2)
  throw Error('existing_readonly_graph_library_anchor_changed');
library=library.replace(marker,"verify(sourceGetter,'getter');")
  .replace(query,"'toFixed','toString','trim','toLowerCase','toUpperCase','replace'")
  .replace(normalizedReturn,`root.scope.crawl();root.traverse({VariableDeclaration(p){
    if(p.node.kind!=='const'||p.node.declarations.length!==1||!p.inList)return;
    const d=p.node.declarations[0],next=p.getSibling(p.key+1);
    if(!t.isIdentifier(d.id)||!t.isCallExpression(d.init)||!next?.isReturnStatement())return;
    const binding=p.scope.getBinding(d.id.name),n=next.node.argument,c=n?.callee;
    if(!binding?.constant||binding.referencePaths.length!==1||!t.isCallExpression(n)||!t.isMemberExpression(c)
      ||c.computed||!t.isIdentifier(c.object,{name:'Math'})||!['min','max'].includes(c.property.name)
      ||!t.isSpreadElement(n.arguments[0])||n.arguments[0].argument!==binding.referencePaths[0].node
      ||!n.arguments.slice(1).every(t.isNumericLiteral))return;
    n.arguments[0].argument=d.init;p.remove();
  }});return root.node;`);
const staged=new Module(anchor+'.v97',module);staged.filename=anchor;staged.paths=Module._nodeModulePaths(path.dirname(anchor));
staged._compile(library,anchor);
function plan(source,code,name,route=[]){
  const result={eligible:false,production_admission:false,component_generated:false,source_or_target_rewritten:false};
  try{
    if(!route.length){const original=require('./v95_readonly_graph_plan_stage.cjs').plan(source,code,name)
      if(original.eligible)return {...original,owner_route:[],production_admission:false};}
    const {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),generate=engine('@babel/generator').default,
      h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{parentOf}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
      sa=parser.parse(parse(source).descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(parse(code).descriptor.script.content,{sourceType:'unambiguous'});
    let src=h.sourceParent(sa),dst=parentOf(ta)
    for(const tag of route){const a=h.registered(sa,src,tag,false),b=h.registered(ta,dst,tag,true)
      if(!a||!b)throw Error('readonly_registered_owner_pair_required');src=a.object;dst=b.object}
    const analysis=staged.exports.analyzeComputedHelpers(source,code),owner='@parent'+route.map(tag=>'.'+tag).join(''),
      proof=analysis.proofs.find(p=>p.component_path===owner&&p.name===name&&
        (p.landed||p.repair_admission==='source_matched_existing_getter')),
      getter=h.one(h.one(dst,'computed')?.value,name),fields=new Set([...h.declared(src,true),
        ...(h.one(src,'computed')?.value?.properties??[]).map(p=>p.key.name??p.key.value)])
    if(!proof||!t.isObjectMethod(getter))throw Error('fresh_complete_owner_readonly_graph_required')
    let context='__sourceIdentityRead_v97';while((source+code).includes(context))context+='_'
    const ctx=(method,args)=>t.callExpression(t.memberExpression(t.identifier(context),t.identifier(method)),args),roots=new Set()
    function lower(n){
      if(!n||typeof n!=='object')return n;if(Array.isArray(n))return n.map(lower)
      if(t.isCallExpression(n)){
        const c=n.callee
        if(n.optional)throw Error('readonly_optional_call_unproven')
        if(t.isMemberExpression(c)&&!c.computed&&t.isIdentifier(c.property,{name:'get'})&&
          t.isMemberExpression(c.object)&&!c.object.computed&&t.isThisExpression(c.object.object)&&t.isIdentifier(c.object.property,{name:'data'})){
          if(n.arguments.length!==1||!t.isStringLiteral(n.arguments[0]))throw Error('readonly_literal_data_read_required')
          const keys=n.arguments[0].value.split('.')
          if(!fields.has(keys[0])||keys.some(k=>!/^\w+$/.test(k)||['__proto__','prototype','constructor'].includes(k)))throw Error('readonly_closed_field_path_required')
          roots.add(keys[0]);return keys.slice(1).reduce((base,key)=>ctx('get',[base,t.stringLiteral(key)]),ctx('root',[t.stringLiteral(keys[0])]))
        }
        if(t.isMemberExpression(c))return ctx('invoke',[lower(c.object),c.computed?lower(c.property):t.stringLiteral(c.property.name),t.arrayExpression(n.arguments.map(lower))])
      }
      if(t.isMemberExpression(n))return ctx('get',[lower(n.object),n.computed?lower(n.property):t.stringLiteral(n.property.name)])
      if(t.isSpreadElement(n))return t.spreadElement(ctx('iterate',[lower(n.argument)]))
      if(t.isThisExpression(n))throw Error('readonly_instance_escape_unproven')
      const out={...n};for(const key of t.VISITOR_KEYS[n.type]??[])out[key]=lower(n[key]);return out
    }
    const callback=generate(t.functionExpression(null,[t.identifier(context)],lower(getter.body)),{comments:false}).code
    return {...result,eligible:true,callback,roots:[...roots],owner_route:route,source_body_sha256:proof.source_body_sha256,
      original_getter_contract:proof.contract,helpers:proof.helpers,contract:'existing_owner_readonly_observer_v97'}
  }catch(error){return {...result,reason:error.message}}
}
exports.plan=plan
if(require.main===module){const input=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(plan(input.source,input.code,input.name,input.route??[])))}
