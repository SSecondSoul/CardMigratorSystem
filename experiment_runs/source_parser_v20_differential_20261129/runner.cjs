// Run only the trusted old/new parser programs; uploaded scripts remain data.
'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),crypto=require('node:crypto'),{createRequire}=require('node:module');
const engineRequire=createRequire(path.join(process.argv[2],'package.json'));
const oldProgram=fs.readFileSync(process.argv[3],'utf8'),newProgram=fs.readFileSync(process.argv[4],'utf8');
const input=JSON.parse(fs.readFileSync(0,'utf8')),rows=[],details=[];
const digest=x=>crypto.createHash('sha256').update(JSON.stringify(x)).digest('hex');
function parse(program,item){
 let output='';
 const sandbox={require(name){return name==='fs'?{readFileSync(file){if(file!==0)throw Error('unexpected_parser_file_access');return item.source;}}:engineRequire(name)},
  process:{argv:['node','trusted-parser',item.filename],stdout:{write(chunk){output+=String(chunk)}},exit(){throw Error('parser_dependency_exit')}},console};
 vm.runInNewContext(program,sandbox,{timeout:20000,filename:'trusted-source-parser.cjs'});
 const value=JSON.parse(output);if(value.error)throw Error('source_parser_failed');return value;
}
for(const item of input){
 const before=parse(oldProgram,item),after=parse(newProgram,item);
 const a=before.analysis.script.options.methods.map(m=>m.name),b=after.analysis.script.options.methods.map(m=>m.name);
 const row={sample_id:item.id,source_sha256:item.source_sha256,before_sha256:digest(before),after_sha256:digest(after),
  before_method_names:a,after_method_names:b,source_blocks_identical:JSON.stringify(before.blocks)===JSON.stringify(after.blocks)};
 row.changed=row.before_sha256!==row.after_sha256;rows.push(row);
 if(row.changed)details.push({sample_id:item.id,before,after});
}
process.stdout.write(JSON.stringify({rows,details}));
