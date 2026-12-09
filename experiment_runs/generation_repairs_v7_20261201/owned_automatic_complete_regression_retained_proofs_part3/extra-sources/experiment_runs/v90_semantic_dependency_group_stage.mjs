// v90 semantic-notice capability derived from v78; native transport changes
// are buffered/replayed unchanged, while Source subscriptions see original deltas.
// Scheduling capability only. No production admission or Source emitter yet.
// Value/property reads and array iteration are different subscriptions, and a
// failed flush must not replace the subscriptions of the last committed render.
export function createDeferredRenderGroup(resolveSemantic=change=>change){
  const ghost={type:4,paths:[{type:1,value:'__sourceCommittedDependency_v78'}]},owners=new Set(),queue=[],buffer=[],replay=new WeakMap()
  let alive=true,nextOwner=0,waiting=false,flushing=false,cursor=0
  const reset=()=>{for(const row of queue)row.pending=false;queue.length=0;cursor=0;waiting=false;flushing=false}
  const prefix=(a,b)=>a.length<=b.length&&a.every((part,i)=>Object.is(part,b[i]))
  const subscriptions=owner=>{
    const values=owner.readDependencies()
    if(!Array.isArray(values)||values.some(v=>!v||!Array.isArray(v.path)||!v.path.length
      ||!['value','iterate','length'].includes(v.kind)||v.path.some(p=>!['string','number'].includes(typeof p))))
      throw Error('committed_typed_source_dependencies_required')
    return values.map(v=>({path:[...v.path],kind:v.kind}))
  }
  const relevant=(dependency,change)=>{
    const path=change.expr.paths.map(p=>p.value),read=dependency.path
    if(change.type===2){
      if(dependency.kind==='value')return false
      if(!prefix(path,read))return false
      return dependency.kind==='iterate'||change.insertions.length!==change.deleteCount
    }
    if(change.type!==1)return false
    if(prefix(path,read))return true
    // SET of an array item invalidates array iteration, not array identity.
    return dependency.kind==='iterate'&&path.length===read.length+1&&prefix(read,path)&&typeof path.at(-1)==='number'
  }
  const publish=()=>{
    const dirty=new Set([...owners].filter(owner=>owner.renderRequested))
    for(const owner of dirty)owner.renderRequested=false
    for(const owner of dirty)if(owner.alive&&owner.refreshView)owner.refreshView()
    const changes=[]
    for(let index=0;index<buffer.length;){
      if(!buffer[index].owner.alive||dirty.has(buffer[index].owner))changes.push(...buffer.splice(index,1))
      else index++
    }
    const compact=[]
    const pathOf=row=>row.change.expr.paths.map(p=>p.value)
    for(const saved of changes){
      const path=pathOf(saved)
      if(compact.some(old=>old.owner===saved.owner&&old.change.type===1&&prefix(pathOf(old),path)))continue
      if(saved.change.type===1)for(let i=compact.length-1;i>=0;i--)
        if(compact[i].owner===saved.owner&&prefix(path,pathOf(compact[i])))compact.splice(i,1)
      compact.push(saved)
    }
    for(const saved of compact)if(saved.owner.alive){
      const current=saved.change.type===1?{...saved.change,value:saved.owner.component.data.get(saved.change.expr)}:saved.change
      const change={...current,expr:ghost};replay.set(change,saved.change.expr);saved.owner.component.data.fire(change)
    }
    for(const owner of dirty)if(owner.alive)owner.dependencies=subscriptions(owner)
  }
  const flush=()=>{
    if(!alive){reset();buffer.length=0;return}
    let success=false;flushing=true
    try{
      for(cursor=0;cursor<queue.length;cursor++){
        const row=queue[cursor];row.pending=false
        if(!row.owner.alive)continue
        const component=row.owner.component,value=component.data.get(row.field)
        if(row.deep||!Object.is(value,row.previous)){
          const previous=row.previous;row.previous=value;row.run.call(component,value,previous)
        }
      }
      success=alive
    }finally{reset();if(success)publish();else for(const owner of owners)owner.renderRequested=false}
  }
  const enqueue=row=>{
    if(row.pending)return;row.pending=true
    let index=queue.length;const floor=flushing?cursor+1:0
    while(index>floor&&queue[index-1].owner.id>row.owner.id)index--
    queue.splice(index,0,row)
  }
  const schedule=()=>{if(!waiting){waiting=true;Promise.resolve().then(flush)}}
  const register=(component,watchers,refreshView=null,readDependencies=null)=>{
    if(typeof readDependencies!=='function')throw Error('committed_typed_source_dependencies_required')
    const owner={component,id:nextOwner++,alive:true,rows:[],refreshView,renderRequested:false,readDependencies}
    owner.dependencies=subscriptions(owner)
    owner.rows=watchers.map(row=>({...row,owner,pending:false,previous:component.data.get(row.field)}))
    const observe=change=>{
      if(!alive||!owner.alive)return
      if(replay.has(change)){change.expr=replay.get(change);replay.delete(change);return}
      const original={...change,expr:change.expr}
      const semantic=resolveSemantic(change)
      if(owner.dependencies.some(dep=>relevant(dep,semantic))){buffer.push({owner,change:original});owner.renderRequested=true}
      for(const row of owner.rows)if(row.field===semantic.expr.paths[0].value)enqueue(row)
      change.expr=ghost;schedule()
    }
    component.data.listen(observe);owners.add(owner)
    const dispose=()=>{owner.alive=false;owners.delete(owner);component.data.unlisten(observe)
      for(let index=buffer.length-1;index>=0;index--)if(buffer[index].owner===owner)buffer.splice(index,1)}
    owner.dispose=dispose;return {id:owner.id,dispose}
  }
  return {register,dispose(){alive=false;reset();buffer.length=0;for(const owner of [...owners])owner.dispose()}}
}

export const scope={production_admission:false,automatic_source_dependency_emitter:false,
  supported:'explicit committed property/array-iteration/array-length dependencies, SET and typed SPLICE notices',
  unproven:['automatic complete Source template/computed branch and loop read derivation',
    'child lifecycle/effect interleaving and whole-artifact regeneration',
    'full Vue scheduler equivalence or arbitrary external observation']}
