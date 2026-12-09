// Staged public-Data observer group. No wrapping native Data methods, private
// San fields, source runtime, new exports/loading format or instance proxy.
export function createDeferredRenderGroup(){
  const ghost={type:4,paths:[{type:1,value:'__sourceDeferredRenderGroup_v47'}]}
  const owners=new Set(),queue=[],buffer=[],replay=new WeakMap()
  let alive=true,nextOwner=0,waiting=false,flushing=false,cursor=0
  const reset=()=>{for(const row of queue)row.pending=false;queue.length=0;cursor=0;waiting=false;flushing=false}
  const publish=()=>{
    // A failed Vue flush drops its scheduled render jobs, not its state writes.
    // A later child-only change must not release a parked parent render. Keep
    // each owner's changes until that owner has a fresh render dependency hit.
    const dirty=new Set([...owners].filter(owner=>owner.renderRequested))
    for(const owner of dirty)owner.renderRequested=false
    for(const owner of dirty)if(owner.alive&&owner.refreshView)owner.refreshView()
    const changes=[]
    for(let index=0;index<buffer.length;){
      if(!buffer[index].owner.alive||dirty.has(buffer[index].owner))changes.push(...buffer.splice(index,1))
      else index++
    }
    for(const saved of changes)if(saved.owner.alive){
      const change={...saved.change,expr:ghost}
      replay.set(change,saved.change.expr)
      saved.owner.component.data.fire(change)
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
          row.run.call(component,value,row.previous);row.previous=value
        }
      }
      success=alive
    }finally{
      reset()
      if(success)publish()
      else for(const owner of owners)owner.renderRequested=false
    }
  }
  const enqueue=row=>{
    if(row.pending)return
    row.pending=true
    let index=queue.length
    const floor=flushing?cursor+1:0
    while(index>floor&&queue[index-1].owner.id>row.owner.id)index--
    queue.splice(index,0,row)
  }
  const schedule=()=>{if(!waiting){waiting=true;Promise.resolve().then(flush)}}
  const register=(component,watchers,refreshView=null,renderFields=null)=>{
    const owner={component,id:nextOwner++,alive:true,rows:[],refreshView,renderRequested:false,
      renderFields:renderFields===null?null:new Set(renderFields)}
    owner.rows=watchers.map(row=>({...row,owner,pending:false,previous:component.data.get(row.field)}))
    const observe=change=>{
      if(!alive||!owner.alive)return
      if(replay.has(change)){change.expr=replay.get(change);replay.delete(change);return}
      const original={...change,expr:change.expr}
      buffer.push({owner,change:original})
      if(owner.renderFields===null||owner.renderFields.has(original.expr.paths[0].value))owner.renderRequested=true
      for(const row of owner.rows)if(row.field===original.expr.paths[0].value)enqueue(row)
      change.expr=ghost;schedule()
    }
    component.data.listen(observe);owners.add(owner)
    const dispose=()=>{
      owner.alive=false;owners.delete(owner);component.data.unlisten(observe)
      for(let index=buffer.length-1;index>=0;index--)if(buffer[index].owner===owner)buffer.splice(index,1)
    }
    owner.dispose=dispose
    return {id:owner.id,dispose}
  }
  return {register,dispose(){alive=false;reset();buffer.length=0;for(const owner of [...owners])owner.dispose()}}
}

export const scope={production_admission:false,required_obligations:[
  'Every participating component registers after its native Data listener and before source effects; parent owner ids must precede child ids.',
  'Writers, source alias identity and computed functions need independent complete proof; source/target getters are pure and total.',
  'No unknown Data listeners, update hooks, watcher-driven watched-root cycles or alternative host error-capture policy.',
  'Structural directives evaluated unconditionally by San must read committed view snapshots, refreshed only on successful publication.',
  'Publication belongs to newly requested owner render jobs, not every owner with parked changes; renderFields requires independent source dependency proof.',
  'This probe does not admit production integration or arbitrary component-tree/watch contracts.'
]}
