// Parser-only diagnosis of frozen registration and template scope; no component execution.
const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const input=JSON.parse(fs.readFileSync(0,'utf8')),requireEngine=createRequire(path.join(input.engine,'package.json'));
const parser=requireEngine('@babel/parser'),sfc=requireEngine('@vue/compiler-sfc'),dom=requireEngine('@vue/compiler-dom');
const traverse=requireEngine('@babel/traverse').default,{one,safe,sourceParent,registered}=requireEngine('./migration_pipeline/utils/source_render_call_semantics.cjs');
const {parentOf,key}=requireEngine('./migration_pipeline/utils/inline_identifier_recovery.cjs');
for(const [side,text] of [['source',input.source],['target',input.code]]){
 const parts=sfc.parse(text),ast=parser.parse(parts.descriptor.script.content,{sourceType:'unambiguous'}),root=side==='source'?sourceParent(ast):parentOf(ast);
 const registry=one(root,'components')?.value,tag='real-time-chart',entry=registered(ast,root,tag,side==='target');
 const declarations=[];traverse(ast,{VariableDeclarator(p){if(p.node.id.name==='RealTimeChart'){
  const binding=p.scope.getBinding('RealTimeChart');declarations.push({constant:binding?.constant,references:binding?.referencePaths.map(r=>({type:r.parent.type,key:key(r.parent)}))});}}});
 const nodes=[];function visit(n,route){let i=0;for(const child of n.children||[])if(child.type===1){
  const p=route+'/'+child.tag+'['+i+++']';if(/chart/i.test(child.tag))nodes.push({tag:child.tag,path:p,attrs:child.props.map(p=>p.loc.source)});visit(child,p);}}
 visit(dom.parse(parts.descriptor.template.content,{onError(){}}),'');
 const child=entry?.object,props=one(child,side==='source'?'props':'dataTypes')?.value;
 process.stdout.write(JSON.stringify({side,rootSafe:safe(root),registrySafe:safe(registry),registered:!!entry,declarations,
  propsSafe:safe(props),height:one(props,'height'),nodes})+'\n');
}
