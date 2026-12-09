'use strict';
// A callback's text does not bind its module captures. Unknown lexical values
// are not assumed equal merely because Source and Target spell the same name.
const path=require('node:path'),engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json')),
  t=engine('@babel/types'),traverse=engine('@babel/traverse').default;
const globals=new Set(['undefined','NaN','Infinity','Math','Date','Number','String','Boolean','Object','Array','JSON','Promise',
  'setTimeout','clearTimeout','setInterval','clearInterval','console','localStorage','window','document','Blob','URL','Notification','Event','Error','TypeError','confirm','alert','prompt']);
function verify(ast,method){
  traverse(ast,{Program(p){if([...globals].some(name=>p.scope.hasOwnBinding(name)))throw Error('source_mounted_native_global_capture_shadowed')}});
  const file=t.file(t.program([t.expressionStatement(t.objectExpression([t.cloneNode(method,true)]))]));
  traverse(file,{ReferencedIdentifier(p){if(!p.scope.getBinding(p.node.name)&&!globals.has(p.node.name))throw Error('source_mounted_external_capture_unproven:'+p.node.name)}});
}
exports.verify=verify;
