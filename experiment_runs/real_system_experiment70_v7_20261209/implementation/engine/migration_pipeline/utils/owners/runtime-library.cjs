'use strict';
// Load this package's trusted runtime factories without requiring Node's ESM
// interop support. Uploaded components are NEVER read or evaluated here.
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),
  engine=require('node:module').createRequire(path.join(__dirname,'../../../package.json')),
  parser=engine('@babel/parser'),t=engine('@babel/types');
const libraries={
  'identity-dependencies.mjs':['createIdentityDependencies'],
  'readonly-cache.mjs':['createIdentityReadonlyCache'],
  'owner-runtime.mjs':['createSourceOwnerJobs','createProfileOwnerRuntime'],
  'read-profile.mjs':['evaluateIdentityProfile'],
  'native-lists.mjs':['installNativeOwnedLists'],
  'writers.mjs':['createOwnedWriterBridge'],
  'number-model.mjs':['coerceNativeNumberModel'],
  'method-bindings.mjs':['bindSourceMethods']
};
for(const [file,names]of Object.entries(libraries)){
  const filename=path.join(__dirname,'runtime',file),text=fs.readFileSync(filename,'utf8'),ast=parser.parse(text,{sourceType:'module'}),functions=[];
  for(const statement of ast.program.body){
    if(!t.isExportNamedDeclaration(statement)||!t.isFunctionDeclaration(statement.declaration)
      ||!statement.declaration.id||!names.includes(statement.declaration.id.name))throw Error('owner_runtime_trusted_library_shape_changed');
    functions.push(statement.declaration);
  }
  if(functions.length!==names.length||new Set(functions.map(fn=>fn.id.name)).size!==names.length)
    throw Error('owner_runtime_trusted_factory_inventory_changed');
  const library=new Module(filename+'.cjs',module);library.filename=filename;library.paths=Module._nodeModulePaths(path.dirname(filename));
  library._compile(functions.map(fn=>text.slice(fn.start,fn.end)).join('\n')+'\nmodule.exports={'+names.join(',')+'};',filename);
  Object.assign(exports,library.exports);
}
Object.freeze(exports);
