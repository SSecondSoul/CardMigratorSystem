// Generic capability, not a diagnostic waiver. A production emitter must prove
// ordinary owned state, matching Source mutations and all live owner bindings.
export function createOwnedRecordNotices(){
  const owners=new Set(),push=Array.prototype.push,splice=Array.prototype.splice
  const forbidden=new Set(['__proto__','prototype','constructor'])
  const ordinary=value=>value!==null&&typeof value==='object'
    &&(Array.isArray(value)||Object.getPrototypeOf(value)===Object.prototype||Object.getPrototypeOf(value)===null)
  const key=value=>typeof value==='string'&&!forbidden.has(value)
  function paths(root,wanted,prefix,visit,ancestors=new Set()){
    if(root===wanted){visit(prefix);return}
    if(!ordinary(root)||ancestors.has(root))return
    const next=new Set(ancestors);next.add(root)
    for(const name of Object.keys(root)){
      const property=Object.getOwnPropertyDescriptor(root,name)
      if(!property||!('value' in property))throw Error('owned_record_accessor_scope_unsupported')
      const part=Array.isArray(root)&&/^(?:0|[1-9]\d*)$/.test(name)&&Number(name)<4294967295?Number(name):name
      if(typeof part==='string'&&forbidden.has(part))continue
      paths(property.value,wanted,prefix.concat(part),visit,next)
    }
  }
  const expression=parts=>({type:4,paths:parts.map(value=>({type:typeof value==='number'?2:1,value}))})
  function markSet(owner,path,value){
    if(value===null||typeof value!=='object')return;
    owner.pendingSets.push(path);
    if(!owner.clearPending){owner.clearPending=true;Promise.resolve().then(()=>{owner.pendingSets.length=0;owner.clearPending=false})}
  }
  function publish(wanted,relative,delta){
    for(const owner of [...owners])if(owner.alive)for(const field of owner.fields){
      paths(owner.component.data.get(field),wanted,[field],prefix=>{
        const path=prefix.concat(relative);let notice=delta;
        if(delta.type===2&&owner.pendingSets.some(set=>set.length<=path.length&&set.every((part,i)=>Object.is(part,path[i])))){
          // A just-assigned array already appears in a queued SET by reference.
          // Replaying its subsequent splice would insert the same item twice.
          notice={type:1,value:wanted};
        }
        if(notice.type===1)markSet(owner,path,notice.value);
        if(owner.alive)owner.notify({...notice,expr:expression(path),option:{force:true}})
      })
    }
  }
  function register(component,fields,notify){
    if(!component?.data||!Array.isArray(fields)||fields.some(name=>!key(name))||new Set(fields).size!==fields.length||typeof notify!=='function')
      throw Error('owned_record_registration_requires_source_fields_and_explicit_notifier')
    const owner={component,fields:[...fields],notify,alive:true,pendingSets:[],clearPending:false};owners.add(owner)
    return ()=>{owner.alive=false;owners.delete(owner)}
  }
  function set(record,name,value){
    if(!ordinary(record)||Array.isArray(record)||!key(name))throw Error('owned_record_set_scope_unsupported')
    const descriptor=Object.getOwnPropertyDescriptor(record,name)
    if(descriptor&&(!('value' in descriptor)||!descriptor.writable)||!descriptor&&!Object.isExtensible(record))
      throw Error('owned_record_set_requires_mutable_ordinary_property')
    const previous=record[name];record[name]=value
    if(!Object.is(previous,value))publish(record,[name],{type:1,value,oldValue:previous})
    return value
  }
  function append(array,...values){
    if(!Array.isArray(array)||Object.getPrototypeOf(array)!==Array.prototype)throw Error('owned_record_array_scope_unsupported')
    const index=array.length,result=Reflect.apply(push,array,values)
    if(values.length)publish(array,[],{type:2,index,deleteCount:0,value:[],insertions:values})
    return result
  }
  function remove(array,...args){
    if(!Array.isArray(array)||Object.getPrototypeOf(array)!==Array.prototype
      ||args.slice(0,2).some(v=>v!==null&&!['number','string','undefined','boolean'].includes(typeof v)))
      throw Error('owned_record_splice_requires_ordinary_array_and_primitive_indexes')
    const length=array.length,number=args.length?Number(args[0]):0,
      integer=Number.isNaN(number)?0:Math.trunc(number),index=integer<0?Math.max(length+integer,0):Math.min(integer,length),
      result=Reflect.apply(splice,array,args),insertions=args.slice(2)
    if(result.length||insertions.length)publish(array,[],{type:2,index,deleteCount:result.length,value:result,insertions})
    return result
  }
  return {register,set,push:append,splice:remove,dispose(){for(const owner of owners)owner.alive=false;owners.clear()}}
}

export const scope={production_admission:false,source_mutation_emitter_implemented:false,fresh_assignment_result_proxy_identity_proven:false,
  supported:'owned mutable ordinary records and arrays, all registered acyclic JSON alias paths, SET/push/splice',
  obligations:['Source/Target mutation statement and evaluation-order proof',
    'complete actual owner registration and Source read-path filtering',
    'typed splice routing must account for San component bind propagation; broadcasting a shared-array delta across an ancestor prop can apply it twice',
    'default async deep-watch/error publication policy is not supplied by this capability',
    'no accessors, custom array prototypes, arbitrary external objects or reflective public-key promise',
    'whole-artifact regeneration required before any nested-mutation diagnostic suppression']}
