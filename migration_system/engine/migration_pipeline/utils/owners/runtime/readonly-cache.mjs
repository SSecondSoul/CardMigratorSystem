// Compose exact identity subscriptions and lazy readonly getters. Rendering,
// owner scheduling, Source lifecycle and full artifact admission are not implied.
export function createIdentityReadonlyCache(resolveState,definitions,dependencies){
  const tokens={},entries=new Map(Object.entries(definitions).map(([name,run])=>[name,
    {name,run,dirty:true,possible:false,value:undefined,version:0,checkedRevision:-1,children:new Map(),active:false}]))
  const binding=name=>({target:tokens,key:name,read:()=>get(name)})
  function get(name){
    const entry=entries.get(name)
    if(!entry)throw Error('identity_cache_getter_required')
    if(entry.active)throw Error('identity_cache_recursive_graph_unproven')
    const revision=dependencies.revision()
    if(entry.checkedRevision===revision)return entry.value
    entry.checkedRevision=revision
    entry.active=true
    try{
      if(!entry.dirty&&entry.possible){
        for(const [child,version]of entry.children){
          get(child)
          if(entries.get(child).version!==version){entry.dirty=true;break}
        }
        entry.possible=false
      }
      if(!entry.dirty)return entry.value
      const children=new Map(),frame=dependencies.begin(key=>{
        if(!entries.has(key))return resolveState(key)
        return {target:tokens,key,read(){
          try{return get(key)}finally{children.set(key,entries.get(key).version)}
        }}
      })
      entry.dirty=false;entry.possible=false
      let value,failure
      try{value=entry.run(frame.context)}catch(error){failure=error}
      if(failure&&String(failure.message).startsWith('identity_')){
        entry.dirty=true;entry.checkedRevision=-1;throw failure
      }
      dependencies.commit(entry,frame);entry.children=children
      if(failure){entry.version++;throw failure}
      if(entry.version===0||!Object.is(value,entry.value))entry.version++
      entry.value=value
      return value
    }finally{entry.active=false}
  }
  function invalidate(affected){
    const changed=new Set()
    for(const entry of entries.values())if(affected.includes(entry)){entry.dirty=true;changed.add(entry.name)}
    let again=true
    while(again){again=false
      for(const entry of entries.values())if(!changed.has(entry.name)&&[...entry.children.keys()].some(name=>changed.has(name))){
        entry.possible=true;changed.add(entry.name);again=true
      }
    }
    return {possible:[...changed],direct_owners:affected.filter(owner=>!entries.has(owner.name)||entries.get(owner.name)!==owner)}
  }
  function notify(change){return invalidate(dependencies.affected(change))}
  return {get,notify,invalidate,binding,has:name=>entries.has(name),inspect(name){
    const entry=entries.get(name);return entry&&{dirty:entry.dirty,possible:entry.possible,version:entry.version,
      children:[...entry.children].map(([name,version])=>({name,version}))}
  },dispose(){for(const entry of entries.values())dependencies.remove(entry);entries.clear()},
  production_admission:false,source_scheduler_or_view_equivalence_proven:false}
}

