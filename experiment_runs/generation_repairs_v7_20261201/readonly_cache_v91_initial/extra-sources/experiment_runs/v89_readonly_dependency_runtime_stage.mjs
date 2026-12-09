// Read-trace capability only. Executes a proven readonly Target getter callback,
// not a Source component, renderer or lifecycle. No public instance proxy.
export function traceReadonly(state,callback){
  const aliases=new WeakMap(),tokens=[],limit=5000
  let visited=0
  const own=(value,key)=>Object.getOwnPropertyDescriptor(value,key)
  const primitive=v=>v===null||!['object','function','symbol'].includes(typeof v)
  const ordinary=v=>v!==null&&typeof v==='object'&&(Array.isArray(v)?Object.getPrototypeOf(v)===Array.prototype:
    Object.getPrototypeOf(v)===Object.prototype||Object.getPrototypeOf(v)===null)
  const blocked=new Set(['__proto__','prototype','constructor'])
  const record=(paths,kind='value')=>{for(const path of paths)tokens.push({path:[...path],kind})}
  function bind(value,path,ancestors=new Set()){
    if(primitive(value))return
    if(!ordinary(value))throw Error('readonly_trace_ordinary_value_required')
    if(++visited>limit)throw Error('readonly_trace_graph_limit')
    const paths=aliases.get(value)??[]
    if(!paths.some(p=>JSON.stringify(p)===JSON.stringify(path)))paths.push(path)
    aliases.set(value,paths)
    if(ancestors.has(value))return
    const next=new Set(ancestors);next.add(value)
    for(const key of Reflect.ownKeys(value)){
      if(typeof key==='symbol'||blocked.has(key))throw Error('readonly_trace_key_contract_required')
      const descriptor=own(value,key)
      if(!('value'in descriptor))throw Error('readonly_trace_accessor_required')
      if(Array.isArray(value)&&key==='length')continue
      const part=Array.isArray(value)&&/^(?:0|[1-9]\d*)$/.test(key)?Number(key):key
      bind(descriptor.value,path.concat(part),next)
    }
  }
  const paths=value=>ordinary(value)?aliases.get(value)??[]:[]
  function root(key){
    if(typeof key!=='string'||blocked.has(key))throw Error('readonly_trace_root_required')
    const descriptor=own(state,key)
    if(!descriptor||!('value'in descriptor))throw Error('readonly_trace_root_own_data_required')
    bind(descriptor.value,[key]);record([[key]])
    return descriptor.value
  }
  function get(value,key){
    if(!primitive(key)||blocked.has(String(key)))throw Error('readonly_trace_member_key_required')
    if(ordinary(value)){
      const descriptor=own(value,key),base=paths(value)
      if(descriptor&&!('value'in descriptor))throw Error('readonly_trace_accessor_required')
      if(!descriptor&&key in value)throw Error('readonly_trace_inherited_member_required')
      if(Array.isArray(value)&&key==='length')record(base,'length')
      else record(base.map(p=>p.concat(Array.isArray(value)&&/^(?:0|[1-9]\d*)$/.test(String(key))?Number(key):String(key))))
      return descriptor?.value
    }
    if(!primitive(value)||value==null)throw Error('readonly_trace_receiver_required')
    return value[key]
  }
  const arrayQueries=new Set(['filter','map','find','findIndex','some','every','reduce','reduceRight','slice','concat',
    'includes','indexOf','lastIndexOf','join'])
  const stringQueries=new Set(['includes','indexOf','lastIndexOf','join','toLowerCase','toUpperCase','trim','trimStart','trimEnd','localeCompare'])
  const mathQueries=new Set(['abs','min','max','round','floor','ceil','pow','sqrt'])
  const dateQueries=new Set(['getTime','getDate','getFullYear','getMonth','getDay','toISOString','toLocaleDateString','toLocaleTimeString','setHours'])
  function invoke(value,key,args){
    if(Array.isArray(value)&&ordinary(value)&&arrayQueries.has(key)){
      if(own(value,key))throw Error('readonly_trace_shadowed_array_query')
      // Registration is not a dependency; callbacks below record only properties
      // they actually read. Native iteration itself is a separate subscription.
      record(paths(value),'iterate')
      return Reflect.apply(Array.prototype[key],value,args)
    }
    if(value===Math&&mathQueries.has(key)&&args.every(primitive))return Math[key](...args)
    if(value===Date&&key==='now'&&!args.length)return Date.now()
    if(value instanceof Date&&Object.getPrototypeOf(value)===Date.prototype&&dateQueries.has(key)
      &&!own(value,key)&&args.every(primitive))return Reflect.apply(Date.prototype[key],value,args)
    if(typeof value==='string'&&stringQueries.has(key)&&args.every(primitive))return Reflect.apply(String.prototype[key],value,args)
    throw Error('readonly_trace_query_receiver_required')
  }
  function iterate(value){
    if(!Array.isArray(value)||!ordinary(value)||Reflect.ownKeys(value).some(k=>typeof k==='symbol'))throw Error('readonly_trace_array_iteration_required')
    record(paths(value),'iterate')
    return Reflect.apply(Array.prototype.values,value,[])
  }
  const value=callback({root,get,invoke,iterate})
  return {value,tokens:[...new Map(tokens.map(row=>[JSON.stringify(row),row])).values()],
    production_admission:false,computed_cache_equivalence_proven:false}
}
