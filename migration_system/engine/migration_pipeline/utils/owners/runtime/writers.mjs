// Mutation primitives for a source-owned, per-root identity runtime. This does
// not supply owner admission, watchers, hooks, export changes or a public proxy.
export function createOwnedWriterBridge(group){
  function array(method,value,args){
    if(!Array.isArray(value)||Object.getPrototypeOf(value)!==Array.prototype||!Array.isArray(args))
      throw Error('owned_writer_native_array_required')
    switch(method){
      case 'push':group.splice(value,value.length,0,...args);return value.length
      case 'unshift':group.splice(value,0,0,...args);return value.length
      case 'splice':return group.splice(value,...args)
      case 'pop':if(args.length)throw Error('owned_writer_pop_arity');return value.length?group.splice(value,value.length-1,1)[0]:undefined
      case 'shift':if(args.length)throw Error('owned_writer_shift_arity');return value.length?group.splice(value,0,1)[0]:undefined
      case 'sort':
      case 'reverse':{
        if(typeof group.notify!=='function')throw Error('owned_writer_semantic_notice_required')
        const previous=value.slice()
        try{return Reflect.apply(Array.prototype[method],value,args)}
        finally{group.notify({type:'splice',target:value,index:0,deleted:previous,insertions:value.slice()})}
      }
      default:throw Error('owned_writer_array_operation_unproven')
    }
  }
  function updateValue(current,operator){
    let next=current,previous
    if(operator==='++')previous=next++
    else if(operator==='--')previous=next--
    else throw Error('owned_writer_update_operator_unproven')
    return {previous,next}
  }
  return {set:group.set,array,update(record,key,operator,prefix){const value=updateValue(record[key],operator);group.set(record,key,value.next);return prefix?value.next:value.previous},
    updateRoot(component,key,operator,prefix){const value=updateValue(component.data.get(key),operator);component.data.set(key,value.next);return prefix?value.next:value.previous},
    production_admission:false,source_owner_hooks_and_whole_artifact_proven:false}
}

