'use strict';
// Trusted-library composition only. Uploaded Source/Target are never executed
// in Node. The extracted factory is embedded into a native San fixture/asset.
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),
  anchor=path.join(__dirname,'v96_identity_owner_runtime_stage.mjs');
let library=fs.readFileSync(anchor,'utf8').replace(/^export /gm,'');
function once(from,to){if(library.split(from).length!==2)throw Error('profile_owner_runtime_anchor_changed');library=library.replace(from,to)}
once('const holder={component,spec,cache:null}','const holder={component,spec,cache:null,controller:null,renderers:[]}')
once('prepared.set(component,holder)',`prepared.set(component,holder)
    for(const [name,definition]of Object.entries(spec.renderer_methods??{})){
      const original=component[name],wasOwn=Object.prototype.hasOwnProperty.call(component,name)
      if(typeof original!=='function')throw Error('source_profile_native_method_receiver_required')
      holder.renderers.push({name,original,wasOwn})
      component[name]=function(...args){const frame=holder.controller?.frame
        return frame?definition.run(frame.context,...args.slice(0,definition.arity)):original.apply(this,args)}
    }`)
once('dependencies.commit(controller.view,frame);controller.versions=versions','controller.frame=frame;controller.versions=versions')
once('  function watchFrame(item){',`  function commitView(controller){
    if(controller.frame){dependencies.commit(controller.view,controller.frame);controller.frame=null}
  }
  function watchFrame(item){`)
once('native={get:data.get,set:data.set,splice:data.splice,push:data.push,unshift:data.unshift,pop:data.pop,shift:data.shift}',
  'native={get:data.get,set:data.set,splice:data.splice,push:data.push,unshift:data.unshift,pop:data.pop,shift:data.shift},nativePhase=component._toPhase')
once('controller={component,spec,view,versions:new Map(),direct:false,bucket,cache:null,owner:null,',
  'controller={component,spec,view,versions:new Map(),frame:null,direct:false,bucket,cache:null,owner:null,')
once('controller.cache=makeCache(controller.resolve,spec.computed??{},dependencies);holder.cache=controller.cache',
  'controller.cache=makeCache(controller.resolve,spec.computed??{},dependencies);holder.cache=controller.cache;holder.controller=controller')
once('data.unlisten(component._dataChanger)',`data.unlisten(component._dataChanger)
    if(!component.lifeCycle.attached)component._dataChanges=null
    component._toPhase=function(phase){if(phase==='attached'||phase==='updated')commitView(controller);return nativePhase.call(this,phase)}`)
once('value:data.get(field),option:{}}))','value:data.raw[field],option:{}}))')
once('    nativeUpdate.call(component)','    try{nativeUpdate.call(component)}finally{commitView(controller)}')
once('      for(const [key,fn]of Object.entries(native))data[key]=fn',`      for(const [key,fn]of Object.entries(native))data[key]=fn
      component._toPhase=nativePhase
      for(const row of holder.renderers){if(row.wasOwn)component[row.name]=row.original;else delete component[row.name]}`)
once('return {prepare,install,set:write,splice:', `return {mounted(component,run){
  const holder=prepared.get(component);if(!holder?.controller)throw Error('source_mounted_installed_owner_required')
  holder.controller.owner.post(()=>{if(!component.lifeCycle.disposed)run()})
},flushMounted(){jobs.flushMounted()},notify:emit,prepare,install,set:write,splice:`)
once("if(!spec.nested_fields?.includes(root))throw Error('identity_owner_nested_write_not_source_proven')",
  "if(!spec.nested_fields?.includes(root)&&!spec.nested_paths?.some(path=>path.length===keys.length&&path.every((part,index)=>String(part)===keys[index])))throw Error('identity_owner_nested_write_not_source_proven')")
// The assembler supplies a trusted, per-spec conversion function; no Source
// callback or caller-provided option can turn all data.set calls into casts.
once('const keys=parts(expr),root=keys[0]',
  'const keys=parts(expr),root=keys[0];if(spec.number_model) value=spec.number_model(component,data,keys,value,option,spec.numeric_paths)')
const staged=new Module(anchor+'.v100',module);staged.filename=anchor;staged.paths=Module._nodeModulePaths(path.dirname(anchor));
staged._compile(library+'\nexports.createProfileOwnerRuntime=createIdentityOwnerRuntime;',anchor)
exports.createProfileOwnerRuntime=staged.exports.createProfileOwnerRuntime
exports.scope={production_admission:false,source_writers_hooks_and_artifact_proven:false}
