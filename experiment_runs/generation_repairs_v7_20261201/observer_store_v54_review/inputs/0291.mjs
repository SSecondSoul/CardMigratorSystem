// Staged public-Data observer group. No wrapping native Data methods, private
// San fields, source runtime, new exports/loading format or instance proxy.
export function createDeferredRenderGroup(){
  const ghost={type:4,paths:[{type:1,value:'__sourceDeferredRenderGroup_v47'}]}
  const owners=new Set(),queue=[],buffer=[],replay=new WeakMap()
  let alive=true,nextOwner=0,waiting=false,flushing=false,cursor=0
  const reset=()=>{for(const row of queue)row.pending=false;queue.length=0;cursor=0;waiting=false;flushing=false}
  const publish=()=>{
    const dirty=new Set(buffer.map(saved=>saved.owner))
    for(const owner of dirty)if(owner.alive&&owner.refreshView)owner.refreshView()
    const changes=buffer.splice(0)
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
    }finally{reset();if(success)publish()}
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
  const register=(component,watchers,refreshView=null)=>{
    const owner={component,id:nextOwner++,alive:true,rows:[],refreshView}
    owner.rows=watchers.map(row=>({...row,owner,pending:false,previous:component.data.get(row.field)}))
    const observe=change=>{
      if(!alive||!owner.alive)return
      if(replay.has(change)){change.expr=replay.get(change);replay.delete(change);return}
      const original={...change,expr:change.expr}
      buffer.push({owner,change:original})
      for(const row of owner.rows)if(row.field===original.expr.paths[0].value)enqueue(row)
      change.expr=ghost;schedule()
    }
    component.data.listen(observe);owners.add(owner)
    const dispose=()=>{owner.alive=false;owners.delete(owner);component.data.unlisten(observe)}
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
  'This probe does not admit production integration or arbitrary component-tree/watch contracts.'
]}
