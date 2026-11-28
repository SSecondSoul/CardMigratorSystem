// Diagnose only our analyzer in memory; never execute uploaded SFC JavaScript.
const fs=require('fs'),Module=require('module'),path=require('path');
const filename=path.resolve(process.argv[2]),proposed=process.argv.includes('--proposed');
let code=fs.readFileSync(filename,'utf8');
if(proposed){
 const old="!['data',...usedMethods].includes(p.node.property.name)",
 next="!['data',...usedMethods].includes(p.node.property.name)&&!(propNames.has(p.node.property.name)&&!['constructor','prototype','__proto__','watch','fire'].includes(p.node.property.name))";
 if(code.split(old).length!==2)throw Error('expected_single_guard');code=code.replace(old,next);
}
const start=code.indexOf('function sourceDataPhase('),end=code.indexOf('function walkNode(',start);
let serial=0;code=code.slice(0,start)+code.slice(start,end).replace(/return result;/g,()=>`return (result.probeStop=${++serial},result);`)+code.slice(end);
const analyzer=new Module(filename,module);analyzer.filename=filename;analyzer.paths=Module._nodeModulePaths(path.dirname(filename));
analyzer._compile(code,filename);
