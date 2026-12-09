'use strict';
// Stage an export of the EXISTING trusted readonly graph implementation. Only
// library code is evaluated in Node; user Source/Target are parsed, never run.
// The export can move into that engine module after compatibility verification.
const path=require('node:path'),fs=require('node:fs'),Module=require('node:module'),
  anchor=path.join(__dirname,'../migration_system/engine/migration_pipeline/utils/source_render_dependency_semantics.cjs');
function compileReadonlyMethod(input){
 const result={eligible:false,production_admission:false,source_component_generated:false,source_or_target_rewritten:false};
 try{
  const source=parseSFC(input.source),target=parseSFC(input.code);
  if(source.errors.length||target.errors.length||!source.descriptor.script||!target.descriptor.script
   ||source.descriptor.scriptSetup||target.descriptor.scriptSetup)throw Error('ordinary_sfc_required');
  const sa=parser.parse(source.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(target.descriptor.script.content,{sourceType:'unambiguous'});
  let original=sourceParent(sa),destination=parentOf(ta),shadow=false;
  for(const ast of [sa,ta]){
   traverse(ast,{Scope(p){if(['Date','Math','Array','Set'].some(name=>p.scope.hasOwnBinding(name)))shadow=true;}});
   walk(ast,n=>{const lhs=t.isAssignmentExpression(n)?n.left:t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})?n.argument:null;
    if(lhs&&t.isMemberExpression(lhs)&&/^(Math\.|Date\.|Array\.prototype\.)/.test(print(lhs)))shadow=true;});
  }
  if(shadow)throw Error('readonly_source_intrinsics_unproven');
  for(const tag of input.route??[]){
   const a=registered(sa,original,tag,false),b=registered(ta,destination,tag,true);
   if(!a||!b)throw Error('registered_owner_pair_required');original=a.object;destination=b.object;
  }
  if(!safe(original)||!safe(destination)||['mixins','extends'].some(k=>one(original,k)||one(destination,k)))throw Error('closed_owner_required');
  const fields=declared(original,true),computed=one(original,'computed')?.value;
  if(computed&&!safe(computed))throw Error('ordinary_computed_required');
  for(const p of computed?.properties??[])fields.add(key(p));
  const used=new Set([...source.descriptor.script.content.matchAll(/[A-Za-z_$][\w$]*/g)].map(m=>m[0]));
  const fresh=prefix=>{let name=prefix;while(used.has(name))name+='_';used.add(name);return name};
  const context=fresh('__sourceReadonlyMethodContext'),ids=new Map([...fields].sort().map(f=>[f,fresh('__sourceReadonlyField_'+f)]));
  if([...fields].some(f=>!id(f)||/^[_$]/.test(f)||one(one(original,'methods')?.value,f)))throw Error('source_field_namespace_unproven');
  const nodes=graph(input.name,original,true,fields,ids,original,sa),names=new Map([...nodes].map(([name])=>[name,fresh('__sourceReadonlyMethod_'+name)])),
    fieldById=new Map([...ids].map(([field,name])=>[name,field]));
  const invoke=(method,args)=>t.callExpression(t.memberExpression(t.identifier(context),t.identifier(method)),args);
  function lower(n){
   if(!n||typeof n!=='object')return n;if(Array.isArray(n))return n.map(lower);
   if(t.isIdentifier(n)&&fieldById.has(n.name))return invoke('root',[t.stringLiteral(fieldById.get(n.name))]);
   if(t.isCallExpression(n)&&t.isMemberExpression(n.callee)){
    const c=n.callee;
    if(own(c)){
     if(!names.has(c.property.name))throw Error('closed_lexical_method_graph_required');
     return t.callExpression(t.identifier(names.get(c.property.name)),n.arguments.map(lower));
    }
    return invoke('invoke',[lower(c.object),c.computed?lower(c.property):t.stringLiteral(c.property.name),t.arrayExpression(n.arguments.map(lower))]);
   }
   if(t.isMemberExpression(n))return invoke('get',[lower(n.object),n.computed?lower(n.property):t.stringLiteral(n.property.name)]);
   if(t.isSpreadElement(n))return t.spreadElement(invoke('iterate',[lower(n.argument)]));
   if(t.isThisExpression(n))throw Error('readonly_instance_escape_required');
   const copy={...n};for(const k of t.VISITOR_KEYS[n.type]??[])copy[k]=lower(n[k]);return copy;
  }
  const root=nodes.get(input.name),declarations=[...nodes].map(([name,spec])=>t.variableDeclaration('const',[
   t.variableDeclarator(t.identifier(names.get(name)),t.arrowFunctionExpression(spec.node.params.map(p=>t.cloneNode(p)),lower(spec.node.body)))]));
  const callback=t.functionExpression(null,[t.identifier(context),...root.node.params.map(p=>t.cloneNode(p))],t.blockStatement([
   ...declarations,t.returnStatement(t.callExpression(t.identifier(names.get(input.name)),root.node.params.map(p=>t.cloneNode(p))))]));
  const methods=one(original,'methods')?.value,hash=require('crypto').createHash('sha256').update(
   [...nodes].map(([name])=>print(one(methods,name))).join('\n')).digest('hex');
  return {...result,eligible:true,callback:print(callback),fields:root.fields,
   computed_boundaries:root.fields.filter(f=>one(computed,f)),parameters:root.node.params.map(p=>p.name),
   methods:[...nodes.keys()],source_method_graph_sha256:hash,
   contract:'existing_source_readonly_render_graph_observer_v93',
   target_render_binding_equivalence_proven:false,source_view_or_scheduler_equivalence_proven:false};
 }catch(error){return {...result,reason:error.message};}
}
const text=fs.readFileSync(anchor,'utf8'),marker='module.exports={run};';
if(text.split(marker).length!==2)throw Error('readonly_library_export_anchor_changed');
const staged=new Module(anchor+'.v93',module);staged.filename=anchor;staged.paths=Module._nodeModulePaths(path.dirname(anchor));
staged._compile(text.replace(marker,'module.exports={run,compileReadonlyMethod};\n'+compileReadonlyMethod.toString()),anchor);
exports.compileReadonlyMethod=staged.exports.compileReadonlyMethod;
if(require.main===module){const p=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(exports.compileReadonlyMethod(p)));}
