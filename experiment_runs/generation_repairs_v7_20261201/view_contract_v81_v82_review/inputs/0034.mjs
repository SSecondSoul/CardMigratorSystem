// Capability only. Source/Target path dependencies, notifier ownership and
// callback/lifecycle contracts still require independent whole-artifact proof.
export function createDeferredRenderGroup(){
  const ghost={type:4,paths:[{type:1,value:'__sourcePathOwnedGroup_v67'}]},owners=new Set(),queue=[],buffer=[],replay=new WeakMap()
  let alive=true,nextOwner=0,waiting=false,flushing=false,cursor=0
  const reset=()=>{for(const row of queue)row.pending=false;queue.length=0;cursor=0;waiting=false;flushing=false}
  const relevant=(dependency,change)=>{
    const path=change.expr.paths.map(p=>p.value),read=typeof dependency==='string'?[dependency]:dependency
    if(!Array.isArray(read)||!read.length)throw Error('render_dependency_path_required')
    // Replacing an ancestor invalidates a leaf. Merely reading an object
    // identity does NOT subscribe to every property below that object.
    if(path.length>read.length)return false
    return path.every((value,i)=>read[i]==='*'||Object.is(read[i],value))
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
    const prefix=(a,b)=>a.length<=b.length&&a.every((part,i)=>Object.is(part.value,b[i].value))
    const compact=[]
    for(const saved of changes){
      const path=saved.change.expr.paths
      if(compact.some(old=>old.owner===saved.owner&&old.change.type===1&&prefix(old.change.expr.paths,path)))continue
      if(saved.change.type===1)for(let i=compact.length-1;i>=0;i--)
        if(compact[i].owner===saved.owner&&prefix(path,compact[i].change.expr.paths))compact.splice(i,1)
      compact.push(saved)
    }
    for(const saved of compact)if(saved.owner.alive){
      // A paused SET may contain an array that was mutated in later turns.
      // Vue publishes its latest state in one render, not SET + duplicate splice.
      const current=saved.change.type===1?{...saved.change,value:saved.owner.component.data.get(saved.change.expr)}:saved.change
      const change={...current,expr:ghost};replay.set(change,saved.change.expr);saved.owner.component.data.fire(change)
    }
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
          // Pinned Vue watch advances its oldValue before calling the handler,
          // including when that handler throws. Retrying must not revive oldValue.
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
  const register=(component,watchers,refreshView=null,renderPaths=null)=>{
    // Unlike the old capability probe, there is no permissive `null = all`
    // fallback. A compiler must supply independently proven Source read paths.
    if(!Array.isArray(renderPaths))throw Error('source_render_dependency_paths_required')
    for(const dependency of renderPaths)relevant(dependency,{expr:{paths:[]}})
    const owner={component,id:nextOwner++,alive:true,rows:[],refreshView,renderRequested:false,renderPaths}
    owner.rows=watchers.map(row=>({...row,owner,pending:false,previous:component.data.get(row.field)}))
    const observe=change=>{
      if(!alive||!owner.alive)return
      if(replay.has(change)){change.expr=replay.get(change);replay.delete(change);return}
      const original={...change,expr:change.expr}
      if(owner.renderPaths.some(path=>relevant(path,original))){buffer.push({owner,change:original});owner.renderRequested=true}
      // Deep subscriptions see descendant writes; shallow callbacks are gated
      // by identity at flush. No cloning or equality JSON serialization.
      for(const row of owner.rows)if(row.field===original.expr.paths[0].value)enqueue(row)
      change.expr=ghost;schedule()
    }
    component.data.listen(observe);owners.add(owner)
    const dispose=()=>{owner.alive=false;owners.delete(owner);component.data.unlisten(observe)
      for(let index=buffer.length-1;index>=0;index--)if(buffer[index].owner===owner)buffer.splice(index,1)}
    owner.dispose=dispose;return {id:owner.id,dispose}
  }
  return {register,dispose(){alive=false;reset();buffer.length=0;for(const owner of [...owners])owner.dispose()}}
}

export const scope={production_admission:false,queued_set_dominates_later_descendant_splice:true,automatic_source_path_derivation_implemented:false,
  obligations:['exact source path read ownership including computed/loops/conditional dependencies',
    'retain Target native computed-slot notifications as well as their Source input paths',
    'source and target alias identity and typed mutation notice equivalence',
    'source lifecycle and cross-owner callback interleaving',
    'child callbacks must not invalidate an already published parent or introduce uncaught effects',
    'conditions read committed view snapshots after successful watcher flush',
    'whole-artifact regeneration before static diagnostic suppression']}
