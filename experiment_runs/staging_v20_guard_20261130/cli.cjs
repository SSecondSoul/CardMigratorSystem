// Compile the trusted staged analyzer with shipping dependency resolution only.
// Uploaded Vue/San text remains parser input; it is never executed here.
const fs=require('fs'),path=require('path'),Module=require('module');
const stage=path.resolve(process.argv[2]),shipping=path.resolve(process.argv[3]);
const analyzer=new Module(shipping,module);
analyzer.filename=shipping;analyzer.paths=Module._nodeModulePaths(path.dirname(shipping));
analyzer._compile(fs.readFileSync(stage,'utf8'),shipping);
