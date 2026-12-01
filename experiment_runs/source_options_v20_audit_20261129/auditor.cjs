// Parser-only audit. No uploaded module is required or evaluated.
'use strict';
const fs=require('node:fs'),path=require('node:path'),{createRequire}=require('node:module');
const requireEngine=createRequire(path.join(process.argv[2],'package.json'));
const parser=requireEngine('@babel/parser'),sfc=requireEngine('@vue/compiler-sfc');
const key=p=>!p.computed&&(p.key?.name??p.key?.value);
const input=JSON.parse(fs.readFileSync(0,'utf8')),rows=[];
for(const item of input){
 const part=sfc.parse(item.source);if(part.errors.length||!part.descriptor.script)throw Error('audit_source_parse_failed');
 const ast=parser.parse(part.descriptor.script.content,{sourceType:'unambiguous'});
 const roots=ast.program.body.flatMap(n=>n.type==='ExportDefaultDeclaration'?[n.declaration]:
  n.type==='ExpressionStatement'&&n.expression.type==='AssignmentExpression'&&n.expression.operator==='='
   &&n.expression.left.type==='MemberExpression'&&!n.expression.left.computed&&n.expression.left.object.name==='module'
   &&n.expression.left.property.name==='exports'?[n.expression.right]:[]);
 if(roots.length!==1||roots[0].type!=='ObjectExpression')throw Error('audit_source_root_unresolved');
 const root=roots[0],groups=new Map();
 for(const p of root.properties){const name=key(p);if(!name)continue;if(!groups.has(name))groups.set(name,[]);groups.get(name).push(p);}
 const duplicateOptions=[...groups].filter(([,ps])=>ps.length>1).map(([name,ps])=>({name,count:ps.length,
  definitions:ps.map(p=>({type:p.type,value_type:p.value?.type??null,start:p.start,end:p.end}))}));
 const methods=groups.get('methods')??[],last=methods.at(-1)?.value;
 const active=last?.type==='ObjectExpression'?last.properties.filter(p=>key(p)&&
  (p.type==='ObjectMethod'||p.type==='ObjectProperty'&&['FunctionExpression','ArrowFunctionExpression'].includes(p.value?.type))).map(key):[];
 const frozen=item.frozen_methods??[];
 rows.push({sample_id:item.id,component:item.component,duplicate_options:duplicateOptions,
  active_method_names:active,frozen_ssm_method_names:frozen,
  missing_active_methods:active.filter(n=>!frozen.includes(n)),
  shadowed_methods_in_frozen_ssm:frozen.filter(n=>!active.includes(n)),
  unknown_root_properties:root.properties.filter(p=>!key(p)).map(p=>p.type)});
}
process.stdout.write(JSON.stringify(rows));
