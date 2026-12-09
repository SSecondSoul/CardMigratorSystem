// Per-instance method receivers, no Vue runtime, public proxy or export change.
export function bindSourceMethods(component,names){
  const restore=[]
  for(const name of names){
    const original=component[name],descriptor=Object.getOwnPropertyDescriptor(component,name)
    if(typeof original!=='function'||descriptor&&(!('value'in descriptor)||!descriptor.writable))
      throw Error('source_method_native_callable_required')
    restore.push({name,original,descriptor});component[name]=original.bind(component)
  }
  return {dispose(){for(const row of restore){if(row.descriptor)Object.defineProperty(component,row.name,row.descriptor);else delete component[row.name]}},
    source_lifecycle_order_or_cleanup_proven:false,production_admission:false}
}

