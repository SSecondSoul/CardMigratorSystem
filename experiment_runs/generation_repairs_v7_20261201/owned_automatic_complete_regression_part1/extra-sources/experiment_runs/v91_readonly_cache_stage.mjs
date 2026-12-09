// Source-owned readonly-cache capability. No rendering, Source lifecycle,
// public instance proxy, San hook installation or production admission.
export function createReadonlyCache(getState,definitions,trace){
  const entries=new Map(Object.entries(definitions).map(([name,run])=>[name,{run,dirty:true,value:undefined,version:0,dependencies:[]}]))
  const prefix=(a,b)=>a.length<=b.length&&a.every((v,i)=>Object.is(v,b[i]))
  const own=(value,key)=>Object.prototype.hasOwnProperty.call(value,key)
  function get(name){
    const entry=entries.get(name)
    if(!entry)throw Error('owned_readonly_cache_definition_required')
    if(!entry.dirty)return entry.value
    entry.dirty=false
    let failure=null,result
    try{
      result=trace(getState(),context=>{
        try{return entry.run(context)}catch(error){failure=error;return undefined}
      })
    }catch(error){entry.dirty=true;throw error}
    if(failure&&String(failure.message).startsWith('readonly_trace_')){
      entry.dirty=true;throw failure
    }
    // Vue refreshComputed retains reads collected before a getter exception,
    // advances its dependency version and keeps the previous cached value.
    entry.dependencies=result.tokens
    if(failure){entry.version++;throw failure}
    if(entry.version===0||!Object.is(entry.value,result.value))entry.version++
    entry.value=result.value
    return entry.value
  }
  function arrayAt(path){
    let value=getState()
    for(const key of path){
      const descriptor=value&&Object.getOwnPropertyDescriptor(value,key)
      if(!descriptor||!('value'in descriptor))throw Error('cache_array_path_own_data_required')
      value=descriptor.value
    }
    if(!Array.isArray(value)||Object.getPrototypeOf(value)!==Array.prototype)throw Error('cache_native_array_required')
    return value
  }
  function notify(change){
    if(![1,2].includes(change.type)||!Array.isArray(change.expr?.paths))throw Error('cache_typed_source_change_required')
    const path=change.expr.paths.map(p=>p.value),dirty=[]
    let before,after,changedIndexes,lengthChanged
    const spliceFacts=()=>{
      if(changedIndexes)return
      after=arrayAt(path);before=Array.prototype.slice.call(after)
      if(!Array.isArray(change.insertions)||!Array.isArray(change.value)||change.value.length!==change.deleteCount
        ||!Number.isInteger(change.index)||change.index<0)throw Error('cache_original_splice_delta_required')
      Array.prototype.splice.call(before,change.index,change.insertions.length,...change.value)
      // Reinsert deleted holes as holes, not explicit undefined properties.
      for(let i=0;i<change.value.length;i++)if(!own(change.value,i))delete before[change.index+i]
      lengthChanged=before.length!==after.length;changedIndexes=new Set()
      for(let i=0;i<Math.max(before.length,after.length);i++)
        if(own(before,i)!==own(after,i)||!Object.is(before[i],after[i]))changedIndexes.add(i)
    }
    const relevant=dependency=>{
      const read=dependency.path
      if(change.type===1){
        if(own(change,'oldValue')&&Object.is(change.oldValue,change.value))return false
        if(prefix(path,read))return true
        return dependency.kind==='iterate'&&path.length===read.length+1&&prefix(read,path)&&typeof path.at(-1)==='number'
      }
      if(!prefix(path,read))return false
      spliceFacts()
      if(read.length===path.length){
        if(dependency.kind==='iterate')return lengthChanged||changedIndexes.size>0
        if(dependency.kind==='length')return lengthChanged
        return false // The array identity itself was not replaced.
      }
      const index=read[path.length]
      return Number.isInteger(index)&&changedIndexes.has(index)
    }
    for(const [name,entry] of entries)if(entry.dependencies.some(relevant)){
      entry.dirty=true;dirty.push(name)
    }
    return dirty
  }
  return {get,notify,inspect(name){
    const entry=entries.get(name)
    return entry&&{dirty:entry.dirty,version:entry.version,dependencies:entry.dependencies.map(row=>({path:[...row.path],kind:row.kind}))}
  },production_admission:false,source_scheduler_or_view_equivalence_proven:false}
}
