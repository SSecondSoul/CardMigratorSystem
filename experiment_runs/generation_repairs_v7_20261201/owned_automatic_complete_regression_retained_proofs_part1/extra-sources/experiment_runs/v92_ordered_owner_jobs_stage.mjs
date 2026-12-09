// Owner-priority scheduling prerequisite. It does not certify Source dependency
// collection, computed/prop semantics, lifecycle hooks or a production artifact.
export function createOrderedOwnerJobs(){
  const owners=new Set(),queue=[],posts=[]
  let nextId=0,waiting=false,flushing=false,cursor=0,alive=true
  const rank=job=>job.kind==='pre'?0:1
  const before=(a,b)=>a.owner.id-b.owner.id||rank(a)-rank(b)||a.order-b.order
  function enqueue(job){
    if(!alive||!job.owner.alive||job.pending)return
    job.pending=true
    let at=queue.length,floor=flushing?cursor+1:0
    while(at>floor&&before(job,queue[at-1])<0)at--
    queue.splice(at,0,job)
    if(!waiting){waiting=true;Promise.resolve().then(flush)}
  }
  function flush(){
    if(!alive)return
    let failure=null;flushing=true
    try{
      const counts=new Map()
      for(cursor=0;cursor<queue.length;cursor++){
        const job=queue[cursor];job.pending=false
        if(!job.owner.alive)continue
        const count=(counts.get(job)??0)+1;counts.set(job,count)
        if(count>100)throw Error('source_owner_job_recursion_scope_exceeded')
        job.run()
      }
    }catch(error){failure=error}
    finally{
      for(const job of queue)job.pending=false
      queue.length=0;cursor=0;waiting=false;flushing=false
      // Already committed earlier owners are not rolled back by a later error.
      // Post callbacks are an explicit capability, not lifecycle equivalence.
      while(posts.length){const row=posts.shift();if(row.owner.alive)row.run()}
    }
    if(failure)throw failure
  }
  function register(render){
    const owner={id:nextId++,alive:true,watchJobs:new Map()};owners.add(owner)
    const view={owner,kind:'render',order:0,pending:false,run:render}
    return {id:owner.id,
      render(){enqueue(view)},
      pre(key,run){let job=owner.watchJobs.get(key)
        if(!job){job={owner,kind:'pre',order:owner.watchJobs.size,pending:false,run};owner.watchJobs.set(key,job)}
        else job.run=run
        enqueue(job)
      },
      post(run){posts.push({owner,run});if(!waiting){waiting=true;Promise.resolve().then(flush)}},
      dispose(){owner.alive=false;owners.delete(owner)},
    }
  }
  return {register,flush,dispose(){alive=false;for(const owner of owners)owner.alive=false;owners.clear();queue.length=0;posts.length=0},
    production_admission:false}
}

// Compatibility experiment for a pinned native San instance. San still owns
// rendering and parent->child bind processing. Only the owner's automatic
// data-changer is detached; explicit owner jobs invoke its native update.
export function installOrderedScalarOwner(component,queue,fields,watchers=[]){
  if(typeof component?._dataChanger!=='function'||typeof component._update!=='function'
    ||typeof component.data?.unlisten!=='function')throw Error('native_san_update_adapter_unavailable')
  const update=component._update,previous=new Map(fields.map(field=>[field,component.data.get(field)])),
    rows=watchers.map(row=>({...row,previous:component.data.get(row.field)}))
  component.data.unlisten(component._dataChanger)
  const owner=queue.register(()=>{
    if(component.lifeCycle.disposed)return
    component._dataChanges=fields.map(field=>({type:1,expr:{type:4,paths:[{type:1,value:field}]},
      value:component.data.get(field),option:{}}))
    update.call(component)
  })
  const listener=change=>{
    const field=change.expr.paths[0].value
    if(!previous.has(field))return
    if(change.type!==1||change.expr.paths.length!==1)throw Error('scalar_owner_adapter_scope_only')
    const value=component.data.get(field),old=previous.get(field);previous.set(field,value)
    if(Object.is(value,old))return
    for(const row of rows)if(row.field===field)owner.pre(field,()=>{
      const current=component.data.get(field)
      if(!Object.is(current,row.previous)){
        const before=row.previous;row.previous=current;row.run.call(component,current,before)
      }
    })
    owner.render()
  }
  component.data.listen(listener)
  return {id:owner.id,dispose(){component.data.unlisten(listener);owner.dispose()},production_admission:false,
    full_native_lifecycle_or_computed_proof:false}
}
