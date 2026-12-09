// Native owner update/scheduler compatibility. Derived from the tested v96/v100 factories.
// No uploaded Source/Target executes in this module. It exports factories only.
export function createSourceOwnerJobs(){
  const queue=[],postQueue=[],owners=new Set();let sequence=0,id=0,cursor=0,waiting=false,flushing=false,alive=true
  const rank=job=>job.kind==='pre'?0:1,
    before=(a,b)=>a.owner.id-b.owner.id||rank(a)-rank(b)||a.sequence-b.sequence
  function enqueue(job){
    if(!alive||!job.owner.alive||job.pending)return
    job.pending=true;job.sequence=sequence++
    let at=queue.length,floor=flushing?cursor+1:0
    while(at>floor&&before(job,queue[at-1])<0)at--
    queue.splice(at,0,job)
    if(!waiting){waiting=true;Promise.resolve().then(flush)}
  }
  function flushMounted(){
    // Vue's app mount drains mounted hooks synchronously after the complete
    // initial DOM has attached. Mutations they enqueue still run in the normal
    // microtask queue, including when a mounted callback throws.
    if(flushing||!alive)return
    try{for(let index=0;index<postQueue.length;index++){
      const job=postQueue[index];if(job.owner.alive)job.run()
    }}finally{postQueue.length=0}
  }
  function flush(){
    if(!alive)return
    flushing=true
    try{
      const counts=new Map()
      do{
        for(cursor=0;cursor<queue.length;cursor++){
          const job=queue[cursor];job.pending=false
          if(!job.owner.alive)continue
          const count=(counts.get(job)??0)+1;counts.set(job,count)
          if(count>100)throw Error('identity_owner_recursive_jobs_unproven')
          job.run()
        }
        queue.length=0;cursor=-1
        // Native child attach happens before parent attach. Keep that enqueue
        // order, but invoke Source mounted hooks only after all native renders.
        for(let index=0;index<postQueue.length;index++){
          const job=postQueue[index];if(job.owner.alive)job.run()
        }
        postQueue.length=0
      }while(queue.length||postQueue.length)
    }finally{
      for(const job of queue)job.pending=false
      queue.length=0;postQueue.length=0;cursor=0;waiting=false;flushing=false
    }
  }
  function register(render){
    const owner={id:id++,alive:true,jobs:new Map()};owners.add(owner)
    const view={owner,kind:'render',pending:false,run:render}
    return {render:()=>enqueue(view),post(run){
      if(!alive||!owner.alive)return
      postQueue.push({owner,run});if(!waiting){waiting=true;Promise.resolve().then(flush)}
    },pre(key,run){let job=owner.jobs.get(key)
      if(!job){job={owner,kind:'pre',pending:false,run};owner.jobs.set(key,job)}else job.run=run
      enqueue(job)
    },dispose(){owner.alive=false;owners.delete(owner)}}
  }
  return {register,flush,flushMounted,dispose(){alive=false;for(const owner of owners)owner.alive=false;owners.clear();queue.length=0;postQueue.length=0},production_admission:false}
}

export function createProfileOwnerRuntime(san,makeDependencies,makeCache,makeJobs){
  const dependencies=makeDependencies(),jobs=makeJobs(),prepared=new WeakMap(),controllers=new Set(),scopes=new Map(),
    own=(value,key)=>Object.prototype.hasOwnProperty.call(value,key),forbidden=new Set(['__proto__','constructor','prototype'])
  const ordinary=value=>value!==null&&typeof value==='object'&&(Array.isArray(value)?Object.getPrototypeOf(value)===Array.prototype:
    Object.getPrototypeOf(value)===Object.prototype||Object.getPrototypeOf(value)===null)
  const keyOf=value=>{
    if(!['string','number'].includes(typeof value)||forbidden.has(String(value)))throw Error('identity_owner_key_scope_unproven')
    return String(value)
  }
  function emit(change){
    const direct=dependencies.affected(change),affected=new Set(direct)
    for(const controller of controllers){
      const result=controller.cache.invalidate(direct)
      for(const field of result.possible){const token=controller.cache.binding(field)
        for(const owner of dependencies.subscribers(token.target,token.key))affected.add(owner)
      }
    }
    for(const scope of affected){const item=scopes.get(scope);if(!item)continue
      if(item.kind==='view'){if(direct.includes(scope))item.controller.direct=true;item.controller.owner.render()}
      else item.controller.owner.pre(scope,()=>runWatcher(item))
    }
  }
  function write(record,key,value,rootBucket=null){
    key=keyOf(key)
    if(!ordinary(record))throw Error('identity_owner_ordinary_record_required')
    const descriptor=Object.getOwnPropertyDescriptor(record,key),hadKey=own(record,key),oldValue=descriptor?.value,
      oldLength=Array.isArray(record)?record.length:undefined
    if(descriptor&&(!('value'in descriptor)||!descriptor.writable)||!descriptor&&!Object.isExtensible(record))
      throw Error('identity_owner_mutable_own_property_required')
    record[key]=value
    emit({type:'set',target:rootBucket??record,key,hadKey,oldValue,value,oldLength})
    return value
  }
  function splice(array,args){
    if(!Array.isArray(array)||!ordinary(array)||args.slice(0,2).some(value=>value!==null&&!['number','string','boolean','undefined'].includes(typeof value)))
      throw Error('identity_owner_native_array_and_primitive_indexes_required')
    const length=array.length,number=args.length?Number(args[0]):0,integer=Number.isNaN(number)?0:Math.trunc(number),
      index=integer<0?Math.max(length+integer,0):Math.min(integer,length),deleted=Array.prototype.splice.apply(array,args)
    if(deleted.length||args.length>2)emit({type:'splice',target:array,index,deleted,insertions:args.slice(2)})
    return deleted
  }
  function prepare(component,spec){
    if(prepared.has(component)||component.data)throw Error('identity_owner_prepare_before_native_data_required')
    const holder={component,spec,cache:null,controller:null,renderers:[]}
    component.computed={...component.computed}
    for(const name of Object.keys(spec.computed??{}))component.computed[name]=()=>holder.cache?holder.cache.get(name):undefined
    prepared.set(component,holder)
    for(const [name,definition]of Object.entries(spec.renderer_methods??{})){
      const original=component[name],wasOwn=Object.prototype.hasOwnProperty.call(component,name)
      if(typeof original!=='function')throw Error('source_profile_native_method_receiver_required')
      holder.renderers.push({name,original,wasOwn})
      component[name]=function(...args){const frame=holder.controller?.frame
        return frame?definition.run(frame.context,...args.slice(0,definition.arity)):original.apply(this,args)}
    }
  }
  function observe(controller){
    const versions=new Map(),frame=dependencies.begin(key=>{
      if(!controller.cache.has(key))return controller.resolve(key)
      const token=controller.cache.binding(key)
      return {...token,read(){const value=token.read();versions.set(key,controller.cache.inspect(key).version);return value}}
    })
    controller.spec.observe(frame.context)
    controller.frame=frame;controller.versions=versions
  }
  function commitView(controller){
    if(controller.frame){dependencies.commit(controller.view,controller.frame);controller.frame=null}
  }
  function watchFrame(item){
    const frame=dependencies.begin(item.controller.resolve),value=frame.context.root(item.spec.field)
    if(item.spec.deep)frame.context.traverse(value)
    dependencies.commit(item.scope,frame)
    return value
  }
  function runWatcher(item){
    if(item.controller.component.lifeCycle.disposed)return
    const value=watchFrame(item)
    if(item.spec.deep||!Object.is(item.previous,value)){
      const previous=item.previous
      // Pinned native Vue updates oldValue before invoking the callback, even
      // when that callback throws. Keep that policy, not a successful-run-only
      // approximation (the watch effect's subscriptions were refreshed above).
      item.previous=value
      item.spec.run.call(item.controller.component,value,previous)
    }
  }
  function install(component){
    const holder=prepared.get(component)
    if(!holder||holder.cache||typeof component._update!=='function'||typeof component._dataChanger!=='function')
      throw Error('identity_owner_native_san_instance_required')
    const {spec}=holder,data=component.data,bucket={},fields=new Set(spec.fields),view={},
      native={get:data.get,set:data.set,splice:data.splice,push:data.push,unshift:data.unshift,pop:data.pop,shift:data.shift},nativePhase=component._toPhase,
      controller={component,spec,view,versions:new Map(),frame:null,direct:false,bucket,cache:null,owner:null,
        resolve:key=>({target:bucket,key,value:data.raw[key]})}
    dependencies.markContainer(bucket)
    for(const field of spec.owned_fields)dependencies.markOwned(data.raw[field])
    controller.cache=makeCache(controller.resolve,spec.computed??{},dependencies);holder.cache=controller.cache;holder.controller=controller
    data.unlisten(component._dataChanger)
    if(!component.lifeCycle.attached)component._dataChanges=null
    component._toPhase=function(phase){if(phase==='attached'||phase==='updated')commitView(controller);return nativePhase.call(this,phase)}
    const nativeUpdate=component._update
    controller.owner=jobs.register(()=>{
      if(component.lifeCycle.disposed)return
      let changed=controller.direct
      if(!changed)for(const [key,version]of controller.versions){controller.cache.get(key)
        if(controller.cache.inspect(key).version!==version){changed=true;break}}
      if(!changed)return
      observe(controller);controller.direct=false
      component._dataChanges=Object.keys(data.raw).map(field=>({type:1,expr:{type:4,paths:[{type:1,value:field}]},value:data.raw[field],option:{}}))
      try{nativeUpdate.call(component)}finally{commitView(controller)}
    })
    function parts(expr){const ast=san.parseExpr(expr)
      if(ast.type!==4||!ast.paths?.length)throw Error('identity_owner_accessor_required')
      return ast.paths.map(part=>keyOf(part.value!==undefined?part.value:san.evalExpr(part,data,component)))
    }
    data.get=function(expr,callee){
      // Only prime the literal root. Native Data.get owns dynamic index
      // evaluation in its supplied callee scope (e.g. a ForNode's row alias).
      if(expr){const ast=typeof expr==='object'?expr:san.parseExpr(expr),root=ast?.paths?.[0]?.value
        if(controller.cache.has(root))data.raw[root]=controller.cache.get(root)}
      return native.get.call(this,expr,callee)
    }
    data.set=function(expr,value,option){
      const keys=parts(expr),root=keys[0];if(spec.number_model) value=spec.number_model(component,data,keys,value,option,spec.numeric_paths)
      if(!fields.has(root))return native.set.call(this,expr,value,option)
      if(controller.cache.has(root))throw Error('identity_owner_readonly_computed_write_unproven')
      if(option?.silent||option?.silence||option?.quiet)throw Error('identity_owner_silent_business_write_unproven')
      if(keys.length===1){
        if(spec.owned_fields.includes(root))dependencies.markOwned(value)
        return write(data.raw,root,value,bucket)
      }
      if(!spec.nested_fields?.includes(root)&&!spec.nested_paths?.some(path=>path.length===keys.length&&path.every((part,index)=>String(part)===keys[index])))throw Error('identity_owner_nested_write_not_source_proven')
      let record=data.raw[root]
      for(const key of keys.slice(1,-1)){
        if(!ordinary(record)||!own(record,key))throw Error('identity_owner_nested_receiver_unproven')
        const descriptor=Object.getOwnPropertyDescriptor(record,key)
        if(!('value'in descriptor))throw Error('identity_owner_accessor_scope_unproven')
        record=descriptor.value
      }
      return write(record,keys.at(-1),value)
    }
    data.splice=function(expr,args,option){
      const keys=parts(expr)
      if(!spec.array_fields?.includes(keys[0]))throw Error('identity_owner_array_write_not_source_proven')
      if(option?.silent||option?.silence||option?.quiet)throw Error('identity_owner_silent_array_write_unproven')
      return splice(data.get(expr),args)
    }
    data.push=function(expr,value,option){const array=data.get(expr);data.splice(expr,[array.length,0,value],option);return array.length}
    data.unshift=function(expr,value,option){const array=data.get(expr);data.splice(expr,[0,0,value],option);return array.length}
    data.pop=function(expr,option){const array=data.get(expr);return array.length?data.splice(expr,[array.length-1,1],option)[0]:undefined}
    data.shift=function(expr,option){return data.splice(expr,[0,1],option)[0]}
    controllers.add(controller);scopes.set(view,{kind:'view',controller})
    const watches=[]
    for(const watcher of spec.watchers??[]){
      const scope={},item={scope,kind:'watch',spec:watcher,controller,previous:undefined};scopes.set(scope,item)
      item.previous=watchFrame(item);watches.push(item)
    }
    observe(controller)
    return {dispose(){
      controller.owner.dispose();controller.cache.dispose();controllers.delete(controller);scopes.delete(view);dependencies.remove(view)
      for(const item of watches){scopes.delete(item.scope);dependencies.remove(item.scope)}
      for(const [key,fn]of Object.entries(native))data[key]=fn
      component._toPhase=nativePhase
      for(const row of holder.renderers){if(row.wasOwn)component[row.name]=row.original;else delete component[row.name]}
    },production_admission:false,all_source_writers_lifecycles_and_artifact_proven:false}
  }
  return {mounted(component,run){
  const holder=prepared.get(component);if(!holder?.controller)throw Error('source_mounted_installed_owner_required')
  holder.controller.owner.post(()=>{if(!component.lifeCycle.disposed)run()})
},flushMounted(){jobs.flushMounted()},notify:emit,prepare,install,set:write,splice:(array,...args)=>splice(array,args),push(array,...values){
    splice(array,[array.length,0,...values]);return array.length
  },dispose(){jobs.dispose();controllers.clear();scopes.clear()},production_admission:false,
  source_template_and_writer_bindings_proven:false}
}

