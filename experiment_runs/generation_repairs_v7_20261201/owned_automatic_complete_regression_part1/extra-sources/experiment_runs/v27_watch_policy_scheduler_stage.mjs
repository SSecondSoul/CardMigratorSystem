// Experimental explicit-write scheduler, using public typed San Data APIs only.
// No store wrapping, proxy, source runtime, private framework calls or policy waiver.
// Scope: synchronous closed writers, no computed/child/native-model observers.
export function createDeferredCommitQueue(component,declaredFields,watchers) {
  const declared=new Set(declaredFields),indices=new Map(watchers.map((w,i)=>[w.field,i]))
  let alive=true,waiting=false,flushing=false,cursor=0
  const queue=[],pending=new Set(),dirty=new Set()
  const clearQueue=()=>{queue.length=0;pending.clear();cursor=0;waiting=false;flushing=false}
  const flush=()=>{
    if(!alive){clearQueue();dirty.clear();return}
    flushing=true;queue.sort((a,b)=>a-b)
    let succeeded=false
    try {
      for(cursor=0;cursor<queue.length;cursor++) {
        if(!alive)break
        const index=queue[cursor];pending.delete(index);watchers[index].run()
      }
      succeeded=alive
    }finally {
      clearQueue()
      // A thrown source callback aborts the remaining callbacks and publication.
      // Retain dirty state for a later successful turn, as Vue's state survives
      // an aborted dev scheduler flush even though its queued render is skipped.
      if(succeeded) {
        const publish=[...dirty];dirty.clear()
        for(const field of publish)component.data.set(field,component.data.get(field),{force:true})
      }
    }
  }
  const enqueue=index=>{
    if(index===undefined||pending.has(index))return
    pending.add(index)
    if(!flushing)queue.push(index)
    else {let at=queue.length-1;while(at>cursor&&queue[at]>index)at--;queue.splice(at+1,0,index)}
  }
  return {
    write(field,value) {
      if(!alive)return
      if(!declared.has(field))throw new TypeError('V27 undeclared explicit write')
      if(Object.is(component.data.get(field),value))return
      component.data.set(field,value,{silent:true,force:true})
      dirty.add(field);enqueue(indices.get(field))
      if(!waiting){waiting=true;Promise.resolve().then(flush)}
    },
    dispose(){alive=false;clearQueue();dirty.clear()}
  }
}

export const scope={
  productionEligible:false,
  requiredStaticObligations:[
    'Every mutation of every render-visible field is an explicit generated queue.write; native data/model/prop writes must be absent or separately handled.',
    'No computed value may be read during silent staging; no child, synchronous watcher, data listener, ref or DOM observer may rely on earlier publication.',
    'Transitive watcher effects are synchronous and source matched; no reentrant watched-root writes, parent error capture, app errorHandler, async callback policy or unknown scheduler hooks.',
    'Declared state identity and watcher key semantics require independent proof; this helper does not address them.',
    'Only the inspected production Vue3 dev default abort policy is modeled; generic application error policies remain blocked.'
  ]
}
