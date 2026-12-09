// Capability probe only. Register after the native San Data listener.
// Existing native computations run on real changes; render records alone are
// deferred through mutable public DataChangeInfo objects. No store wrapping,
// private component fields, Vue runtime, source execution or instance proxy.
export function createRootWatchRenderQueue(component,watchers){
  const ghost={type:4,paths:[{type:1,value:'__sourceDeferredRenderProbe_v46'}]}
  const queue=[],pending=[],buffer=[],previous=watchers.map(row=>component.data.get(row.field))
  const replay=new WeakMap()
  let alive=true,waiting=false,cursor=0
  const reset=()=>{queue.length=0;pending.length=0;cursor=0;waiting=false}
  const publish=()=>{
    const changes=buffer.splice(0)
    for(const saved of changes){
      const record={...saved,expr:ghost}
      replay.set(record,saved.expr)
      component.data.fire(record)
    }
  }
  const flush=()=>{
    if(!alive){reset();buffer.length=0;return}
    let succeeded=false
    try{
      for(cursor=0;cursor<queue.length;cursor++){
        if(!alive)break
        const index=queue[cursor],row=watchers[index]
        pending[index]=false
        const current=component.data.get(row.field)
        if(row.deep||!Object.is(current,previous[index])){
          row.run.call(component,current,previous[index])
          previous[index]=current
        }
      }
      succeeded=alive
    }finally{
      reset()
      if(succeeded)publish()
      // Failed source callbacks keep state and deferred render records. A later
      // successful turn can publish that state, as in the inspected Vue3 policy.
    }
  }
  const observe=change=>{
    if(!alive)return
    if(replay.has(change)){
      change.expr=replay.get(change);replay.delete(change);return
    }
    const saved={...change,expr:change.expr}
    buffer.push(saved)
    const root=saved.expr.paths[0].value
    watchers.forEach((row,index)=>{
      if(row.field===root&&!pending[index]){pending[index]=true;queue.push(index)}
    })
    // The native listener has already updated computed state and enqueued this
    // same change object. Its queued DOM work sees only the inert expression.
    change.expr=ghost
    if(!waiting){waiting=true;Promise.resolve().then(flush)}
  }
  component.data.listen(observe)
  return {dispose(){alive=false;reset();buffer.length=0;component.data.unlisten(observe)}}
}

export const scope={production_admission:false,required_obligations:[
  'All observed source/target writer and computed semantics must already match; this helper does not repair immutable clone or shared-child alias errors.',
  'Source computed values must be pure and total in the proved ordinary-data scope.',
  'No source/target update hooks or unknown Data listeners may observe inert render turns or listener order.',
  'Watcher effects must not reenter watched roots; callback receiver, parameters, order and complete transitive bodies require proof.',
  'This flat-root probe does not admit child prop/watch interactions, error-capture profiles or production integration.'
]}
