// Transport to San and Source dependency invalidation are distinct contracts.
// Keep the original mutation even when an ancestor-prop route uses native SET
// instead of SPLICE to avoid applying the shared array mutation twice.
export function createSemanticNoticeTransport(makeRecords,makeNotice){
  const semantics=new WeakMap()
  const semanticOf=change=>semantics.get(change)??change
  function records(){
    const base=makeRecords();let operation=null
    const run=(delta,fn)=>{const saved=operation;operation=delta;try{return fn()}finally{operation=saved}}
    return {
      register(component,fields,notify){return base.register(component,fields,change=>{
        if(!operation)throw Error('source_mutation_semantics_required')
        semantics.set(change,{...operation,expr:change.expr,option:change.option})
        notify(change)
      })},
      set(record,key,value){
        const descriptor=Object.getOwnPropertyDescriptor(record,key)
        // Do not evaluate a getter in order to describe a rejected mutation.
        const previous=descriptor&&'value'in descriptor?descriptor.value:undefined
        return run({type:1,value,oldValue:previous},()=>base.set(record,key,value))
      },
      push(array,...values){
        const index=array.length
        return run({type:2,index,deleteCount:0,value:[],insertions:values},()=>base.push(array,...values))
      },
      splice(array,...args){
        if(args.slice(0,2).some(v=>v!==null&&!['number','string','undefined','boolean'].includes(typeof v)))
          throw Error('source_semantic_splice_indexes_required')
        const length=array.length,number=args.length?Number(args[0]):0,
          integer=Number.isNaN(number)?0:Math.trunc(number),index=integer<0?Math.max(length+integer,0):Math.min(integer,length),
          count=args.length===0?0:args.length===1?length-index:Math.min(Math.max(Number(args[1])||0,0),length-index),
          deleted=Array.prototype.slice.call(array,index,index+count)
        return run({type:2,index,deleteCount:deleted.length,value:deleted,insertions:args.slice(2)},()=>base.splice(array,...args))
      },
      dispose(){base.dispose()},
    }
  }
  function notice(component,plan){
    let current=null
    const forwarded={data:{get:expr=>component.data.get(expr),fire:change=>{
      if(!current)throw Error('source_notice_semantics_required')
      semantics.set(change,current)
      return component.data.fire(change)
    }}}
    const route=makeNotice(forwarded,plan)
    return change=>{const saved=current;current=semanticOf(change);try{return route(change)}finally{current=saved}}
  }
  return {records,notice,semanticOf,production_admission:false}
}
