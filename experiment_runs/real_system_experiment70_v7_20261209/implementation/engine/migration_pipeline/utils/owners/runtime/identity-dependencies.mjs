// Observation/invalidation capability for ordinary Source-owned state. Actual
// object identity is retained across failed commits and root replacements.
// There is no public instance/data proxy, renderer or production admission.
export function createIdentityDependencies(){
  const reactive=new WeakSet(),deepOwned=new WeakSet(),committed=new Map(),labels=new WeakMap(),observedTargets=new WeakSet()
  let nextLabel=0,revision=0
  const own=(object,key)=>Object.prototype.hasOwnProperty.call(object,key)
  const ordinary=value=>value!==null&&typeof value==='object'&&(Array.isArray(value)?Object.getPrototypeOf(value)===Array.prototype:
    Object.getPrototypeOf(value)===Object.prototype||Object.getPrototypeOf(value)===null)
  const blocked=new Set(['__proto__','prototype','constructor'])
  const keyOf=key=>{
    if(typeof key==='symbol'||typeof key==='object'&&key!==null||typeof key==='function')throw Error('identity_primitive_key_required')
    const value=String(key);if(blocked.has(value))throw Error('identity_reflective_key_unproven');return value
  }
  const index=key=>/^(?:0|[1-9]\d*)$/.test(key)&&Number(key)<4294967295
  function markOwned(value,seen=new Set()){
    if(value===null||typeof value!=='object')return
    if(value instanceof Date&&Object.getPrototypeOf(value)===Date.prototype)return
    if(!ordinary(value))throw Error('identity_ordinary_owned_graph_required')
    if(seen.has(value))return;seen.add(value)
    if(seen.size>5000)throw Error('identity_graph_capacity')
    for(const key of Reflect.ownKeys(value)){
      if(typeof key==='symbol'||blocked.has(key))throw Error('identity_owned_key_scope_unproven')
      const descriptor=Object.getOwnPropertyDescriptor(value,key)
      if(!('value'in descriptor))throw Error('identity_accessor_scope_unproven')
      if(key!=='length'||!Array.isArray(value))markOwned(descriptor.value,seen)
    }
    // A failed graph traversal must not publish partial reactive ownership.
    if(arguments.length<2)for(const record of seen){reactive.add(record);deepOwned.add(record)}
  }
  function markContainer(value){
    if(!ordinary(value))throw Error('identity_shallow_container_required')
    reactive.add(value)
  }
  function begin(resolveRoot){
    const dependencies=[]
    const record=(target,key,kind='value')=>{
      if(!target||typeof target!=='object')throw Error('identity_dependency_target_required')
      key=key===null?null:keyOf(key)
      if(!dependencies.some(row=>row.target===target&&row.key===key&&row.kind===kind))dependencies.push({target,key,kind})
    }
    const root=name=>{const resolved=resolveRoot(name);record(resolved.target,resolved.key);
      return resolved.read?resolved.read():resolved.value}
    function get(value,key){
      key=keyOf(key)
      if(ordinary(value)){
        const descriptor=Object.getOwnPropertyDescriptor(value,key)
        if(descriptor&&!('value'in descriptor))throw Error('identity_accessor_scope_unproven')
        if(!descriptor&&key in value)throw Error('identity_inherited_member_scope_unproven')
        if(reactive.has(value))record(value,Array.isArray(value)&&key==='length'?null:key,
          Array.isArray(value)&&key==='length'?'length':'value')
        return descriptor?.value
      }
      if(value===null||value===undefined||typeof value==='object'||typeof value==='function')throw Error('identity_read_receiver_scope_unproven')
      return value[key]
    }
    function iterate(value){
      if(!Array.isArray(value)||!ordinary(value))throw Error('identity_array_iteration_required')
      if(reactive.has(value))record(value,null,'iterate')
      return Array.prototype.values.call(value)
    }
    const iteratingQueries=new Set(['filter','map','find','findIndex','some','every','reduce','reduceRight',
      'includes','indexOf','lastIndexOf','join'])
    const stringQueries=new Set(['includes','indexOf','lastIndexOf','toLowerCase','toUpperCase','trim','trimStart','trimEnd','localeCompare','replace','split','padStart','toString'])
    const dateQueries=new Set(['getTime','getDate','getFullYear','getMonth','getDay','toISOString','toLocaleDateString','toLocaleTimeString','setHours'])
    const mathQueries=new Set(['abs','min','max','round','floor','ceil','pow','sqrt'])
    const primitive=value=>value===null||!['object','function','symbol'].includes(typeof value)
    function invoke(value,key,args){
      key=keyOf(key)
      if(Array.isArray(value)&&ordinary(value)&&iteratingQueries.has(key)){
        if(own(value,key))throw Error('identity_shadowed_array_query')
        if(reactive.has(value))record(value,null,'iterate')
        return Reflect.apply(Array.prototype[key],value,args)
      }
      if(value===Math&&mathQueries.has(key)&&args.every(primitive))return Math[key](...args)
      if(value===Date&&key==='now'&&!args.length)return Date.now()
      if(value instanceof Date&&Object.getPrototypeOf(value)===Date.prototype&&dateQueries.has(key)
        &&!own(value,key)&&args.every(primitive))return Reflect.apply(Date.prototype[key],value,args)
      if(typeof value==='string'&&stringQueries.has(key)&&args.every(primitive))return Reflect.apply(String.prototype[key],value,args)
      if(typeof value==='number'&&['toString','toFixed'].includes(key)&&args.every(primitive))return Reflect.apply(Number.prototype[key],value,args)
      throw Error('identity_query_receiver_unproven')
    }
    function traverse(value,seen=new Set()){
      if(!ordinary(value)||seen.has(value))return
      seen.add(value)
      if(Array.isArray(value)){
        const length=get(value,'length')
        if(length>10000)throw Error('identity_traverse_capacity')
        for(let i=0;i<length;i++)traverse(get(value,i),seen)
      }else{
        if(reactive.has(value))record(value,null,'keys')
        for(const key of Object.keys(value))traverse(get(value,key),seen)
      }
    }
    return {context:{root,get,invoke,iterate,traverse},dependencies,production_admission:false}
  }
  function commit(owner,frame){
    committed.set(owner,[...frame.dependencies]);for(const row of frame.dependencies)observedTargets.add(row.target)
  }
  function remove(owner){committed.delete(owner)}
  function affected(change){
    if(!change.target||typeof change.target!=='object')throw Error('identity_source_mutation_target_required')
    // A shallow prop can contain an ordinary but non-reactive external record.
    // Mutating it has no Source dep/global-epoch notification.
    if(!reactive.has(change.target))return []
    if(deepOwned.has(change.target)){
      if(change.type==='set')markOwned(change.value)
      if(change.type==='splice')for(const value of change.insertions)markOwned(value)
    }
    let facts=null
    function spliceFacts(){
      if(facts)return facts
      const after=change.target
      if(!Array.isArray(after)||!ordinary(after)||after.length>10000||!Array.isArray(change.deleted)
        ||!Number.isInteger(change.index)||!Array.isArray(change.insertions))throw Error('identity_original_splice_required')
      const before=after.slice();before.splice(change.index,change.insertions.length,...change.deleted)
      for(let i=0;i<change.deleted.length;i++)if(!own(change.deleted,i))delete before[change.index+i]
      const changed=new Set()
      for(let i=0;i<Math.max(before.length,after.length);i++)
        if(own(after,i)?i>=before.length||!Object.is(before[i],after[i]):own(before,i))changed.add(String(i))
      facts={changed,length:before.length!==after.length};return facts
    }
    const matches=row=>{
      if(row.target!==change.target)return false
      if(change.type==='splice'){
        const facts=spliceFacts()
        return row.kind==='iterate'?facts.changed.size>0||facts.length:row.kind==='length'?facts.length:
          row.kind==='value'&&facts.changed.has(row.key)
      }
      const key=keyOf(change.key),array=Array.isArray(change.target),numeric=array&&index(key),
        hadKey=numeric&&Number.isInteger(change.oldLength)?Number(key)<change.oldLength:change.hadKey,
        changed=change.type==='delete'?change.hadKey:!hadKey||!Object.is(change.oldValue,change.value)
      if(!changed)return false
      if(array&&key==='length')return row.kind==='length'||row.kind==='iterate'||
        row.kind==='value'&&index(row.key)&&Number(row.key)>=change.value
      if(row.kind==='keys')return change.type==='delete'||!hadKey
      if(row.kind==='iterate')return numeric
      if(row.kind==='length')return numeric&&!hadKey&&change.type!=='delete'
      return row.key===key
    }
    const owners=[...committed].filter(([,rows])=>rows.some(matches)).map(([owner])=>owner),
      key=change.type==='splice'?null:keyOf(change.key),
      hadKey=Array.isArray(change.target)&&index(key)&&Number.isInteger(change.oldLength)?Number(key)<change.oldLength:change.hadKey,
      changed=change.type==='splice'?spliceFacts().changed.size>0||spliceFacts().length:
        change.type==='delete'?change.hadKey:!hadKey||!Object.is(change.oldValue,change.value)
    // Native Vue advances its global epoch for an actual observed dep trigger,
    // or an object without a dep-map. An existing map with no matching key does
    // not advance it. This matters after a nested getter throws during refresh.
    if(changed&&(owners.length||!observedTargets.has(change.target)))revision++
    return owners
  }
  function describe(frame){return frame.dependencies.map(row=>{
    if(!labels.has(row.target))labels.set(row.target,'object-'+nextLabel++)
    return {target:labels.get(row.target),key:row.key,kind:row.kind}
  })}
  function subscribers(target,key){return [...committed].filter(([,rows])=>rows.some(row=>row.target===target&&row.key===key)).map(([owner])=>owner)}
  return {markOwned,markContainer,begin,commit,remove,affected,describe,subscribers,revision:()=>revision,production_admission:false,
    source_owner_scope_or_scheduler_proven:false}
}

