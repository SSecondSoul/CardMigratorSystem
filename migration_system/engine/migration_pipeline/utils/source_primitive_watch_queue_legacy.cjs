'use strict';
// Staged primitive default-watch queue. Register the real native San watches
// before start(), so they see original change expressions, never inert ones.
function createPrimitiveRenderQueue(component,watchers,renderFields,refreshView=null,ghostKey='__primitiveRender_v53'){
  const ghost={type:4,paths:[{type:1,value:ghostKey}]},fields=new Set(renderFields)
  const queue=[],pending=[],buffer=[],replay=new WeakMap(),previous=watchers.map(row=>component.data.get(row.field))
  let alive=true,started=false,waiting=false,cursor=0,renderRequested=false
  const reset=()=>{queue.length=0;pending.length=0;cursor=0;waiting=false}
  const publish=()=>{
    if(!renderRequested)return
    renderRequested=false
    if(refreshView)refreshView()
    const changes=buffer.splice(0)
    for(const saved of changes){
      const change={...saved,expr:ghost}
      replay.set(change,saved.expr);component.data.fire(change)
    }
  }
  const flush=()=>{
    if(!alive){reset();buffer.length=0;return}
    let success=false
    try{
      for(cursor=0;cursor<queue.length;cursor++){
        const index=queue[cursor],row=watchers[index];pending[index]=false
        if(!alive)break
        const current=component.data.get(row.field)
        if(!Object.is(current,previous[index])){
          // The inspected Vue browser policy advances the watched value even
          // when the callback reports an error and aborts the queued render.
          // A same-value bounce on recovery must not invoke that callback again.
          const old=previous[index];previous[index]=current;row.run(current,old)
        }
      }
      success=alive
    }finally{reset();if(success)publish();else renderRequested=false}
  }
  const schedule=()=>{if(!waiting){waiting=true;Promise.resolve().then(flush)}}
  const observe=change=>{
    if(!alive)return
    if(replay.has(change)){change.expr=replay.get(change);replay.delete(change);return}
    buffer.push({...change,expr:change.expr})
    if(fields.has(change.expr.paths[0].value))renderRequested=true
    change.expr=ghost;schedule()
  }
  return {
    enqueue(index){
      if(!alive||pending[index])return
      pending[index]=true;queue.push(index);schedule()
    },
    start(){if(alive&&!started){component.data.listen(observe);started=true}},
    dispose(){alive=false;reset();renderRequested=false;buffer.length=0;if(started)component.data.unlisten(observe)},
  }
}

const scope={production_admission:false,required_obligations:[
  'Default Source watchers over a proved boolean/string domain; native San does not encode every numeric Object.is change.',
  'Native watch registration must precede observer start, and registration must precede Source-created effects.',
  'Complete Source-matched writers/callback effects, pure total computed values, exact render dependencies, and owned committed conditions are independently required.',
  'No watcher reentry, unknown Data listeners/update hooks, source ancestors with error capture or alternative global error policy.',
  'This primitive root capability does not discharge deep, aliased child, arbitrary public-value or production-artifact ownership contracts.',
]}

exports.createPrimitiveRenderQueue=createPrimitiveRenderQueue;
exports.scope=scope;
