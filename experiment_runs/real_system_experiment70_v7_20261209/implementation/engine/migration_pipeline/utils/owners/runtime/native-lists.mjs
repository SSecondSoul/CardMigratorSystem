// Per-instance native San list compatibility. Data/children remain native San;
// only committed key->instance association and DOM moves are retained here.
// Source template/writer/hook and whole-artifact admission are separate gates.
export function installNativeOwnedLists(component,san,selectValues=[]){
  if(san.version!=='3.15.6'||typeof component._update!=='function'||typeof component._toPhase!=='function')
    throw Error('native_owned_list_pinned_runtime_required')
  const frames=new Map(),nativeUpdate=component._update,nativePhase=component._toPhase
  let alive=true
  const ordinary=value=>value!==null&&typeof value==='object'&&(Array.isArray(value)?Object.getPrototypeOf(value)===Array.prototype:
    Object.getPrototypeOf(value)===Object.prototype||Object.getPrototypeOf(value)===null)
  const own=(value,key)=>Object.prototype.hasOwnProperty.call(value,key),expr=key=>({type:4,paths:[{type:1,value:key}]}),
    set=(key,value)=>({type:1,expr:expr(key),value,option:{}})
  // Same ordinary-index LIS algorithm as pinned Vue's keyed reconciler (MIT).
  // It is a standalone sequence utility, not a Vue runtime in the San target.
  function sequence(array){
    const previous=array.slice(),result=[0]
    for(let index=0;index<array.length;index++){
      const value=array[index]
      if(value===0)continue
      const last=result[result.length-1]
      if(array[last]<value){previous[index]=last;result.push(index);continue}
      let low=0,high=result.length-1
      while(low<high){const middle=(low+high)>>1;if(array[result[middle]]<value)low=middle+1;else high=middle}
      if(value<array[result[low]]){if(low>0)previous[index]=result[low-1];result[low]=index}
    }
    let count=result.length,last=result[count-1]
    while(count-->0){result[count]=last;last=previous[last]}
    return result
  }
  function keyPath(node){
    const track=node.param.trackBy
    if(!track)return null
    if(track.type===4&&track.paths.length===1&&track.paths[0].value===node.param.index)return null
    if(track.type!==4||track.paths[0]?.value!==node.param.item
      ||track.paths.slice(1).some(part=>![1,2].includes(part.type)||['constructor','prototype','__proto__'].includes(String(part.value))))
      throw Error('native_owned_list_static_item_key_required')
    return track.paths.slice(1).map(part=>part.value)
  }
  function keys(values,path){
    if(path===null)return values.map((_,index)=>index)
    const seen=new Set()
    return values.map(value=>{
      for(const key of path){
        if(!ordinary(value)||!own(value,key))throw Error('native_owned_list_ordinary_key_path_required')
        const descriptor=Object.getOwnPropertyDescriptor(value,key)
        if(!('value'in descriptor))throw Error('native_owned_list_accessor_key_unproven')
        value=descriptor.value
      }
      if(value==null||!['string','number','boolean','bigint','symbol'].includes(typeof value)
        ||typeof value==='number'&&Number.isNaN(value)||seen.has(value))throw Error('native_owned_list_unique_primitive_keys_required')
      seen.add(value);return value
    })
  }
  function captureNode(node){
    if(!Array.isArray(node.listData)||node.children.length!==node.listData.length)throw Error('native_owned_list_array_frame_required')
    if(node.aNode.forRinsed?.directives?.transition)throw Error('native_owned_list_transition_protocol_unproven')
    const path=keyPath(node),old=frames.get(node)
    if(!old){
      const frame={path,keys:keys(node.listData,path),children:[...node.children],update:node._update}
      frames.set(node,frame)
      node._update=function(changes){return updateList(node,frame,changes)}
    }else{old.path=path;old.keys=keys(node.listData,path);old.children=[...node.children]}
  }
  function capture(){
    const visited=new Set()
    function selectValue(node){
      if(!selectValues.length||node.tagName!=='select'||node.el?.tagName!=='SELECT'||node.el.multiple)return;
      const values=node.aNode?.props?.filter(prop=>prop.name==='value'&&!prop.x)??[];
      if(values.length!==1||values[0].expr?.type!==4||values[0].expr.paths.some(part=>![1,2].includes(part.type)))return;
      const path=values[0].expr.paths.map(part=>String(part.value)),
        options=Array.from(node.el.options,option=>option.getAttribute('value'));
      if(!selectValues.some(plan=>plan.path.length===path.length&&plan.path.every((part,index)=>part===path[index])
        &&plan.option_values.length===options.length&&plan.option_values.every((value,index)=>value===options[index])))return;
      // Native DOM property assignment performs the same null/string coercion
      // as Vue's one-way select value update, after all native options exist.
      const value=san.evalExpr(values[0].expr,node.scope??component.data,node.owner??component);
      node.el.value=value==null?'':String(value);
    }
    function walk(node){
      if(!node||visited.has(node)||node.nodeType===5&&node!==component)return
      visited.add(node)
      selectValue(node)
      if(node.nodeType===3&&Array.isArray(node.listData))captureNode(node)
      for(const child of node.children??[])walk(child)
    }
    selectValue(component)
    if(component._rootNode)walk(component._rootNode);else for(const child of component.children??[])walk(child)
    for(const node of frames.keys())if(!visited.has(node))frames.delete(node)
  }
  function rootElement(child){
    if(!child.el||child.el.nodeType!==1||child._rootNode&&child._rootNode.nodeType!==4)
      throw Error('native_owned_list_single_native_root_required')
    return child.el
  }
  function createChild(node,item,index,example){
    const a=node.aNode.forRinsed,scope=new example.Scope(node,item,index)
    if(scope.parent!==node.scope||scope.raw[node.param.item]!==item)throw Error('native_owned_list_item_scope_constructor_unproven')
    if(a.Clazz)return new a.Clazz(a,node,scope,node.owner)
    if(a.elem)return new example.Constructor(a,node,scope,node.owner)
    const Native=node.owner.components?.[a.tagName]
    if(typeof Native!=='function')throw Error('native_owned_list_registered_native_constructor_required')
    return new Native({source:a,owner:node.owner,scope,parent:node})
  }
  function updateList(node,frame,changes){
    if(!alive)return frame.update.call(node,changes)
    const value=san.evalExpr(node.param.value,node.scope,node.owner),values=value==null?[]:value
    if(!Array.isArray(values))throw Error('native_owned_list_array_update_required')
    const newKeys=keys(values,frame.path),oldChildren=frame.children,oldKeys=frame.keys
    if(!oldChildren.length){frame.update.call(node,changes);captureNode(node);return}
    if(oldChildren.length!==oldKeys.length)throw Error('native_owned_list_committed_frame_mismatch')
    const byKey=new Map(oldKeys.map((key,index)=>[key,index])),next=new Array(values.length),indices=new Array(values.length).fill(0),
      retained=new Set(),element=node.el.parentNode,
      example={Scope:oldChildren[0].scope.constructor,Constructor:oldChildren[0].constructor}
    // Preserve the old key values, not a re-read of mutable business records.
    for(let index=0;index<values.length;index++){
      const oldIndex=byKey.get(newKeys[index])
      if(oldIndex!==undefined){next[index]=oldChildren[oldIndex];indices[index]=oldIndex+1;retained.add(oldIndex)}
    }
    for(let index=0;index<oldChildren.length;index++)if(!retained.has(index))oldChildren[index].dispose()
    // Native nodes still evaluate attributes, propagate component props, and
    // render their own DOM. Item SETs also cover in-place record mutations.
    for(let index=0;index<values.length;index++)if(next[index]){
      const child=next[index],scope=child.scope
      scope.raw[node.param.item]=values[index];scope.raw[scope.indexName]=index
      const notices=[...changes,set(node.param.item,values[index])]
      if(node.param.index)notices.push(set(node.param.index,index))
      child._update(notices)
    }
    const stable=sequence(indices);let at=stable.length-1,before=node.el
    for(let index=values.length-1;index>=0;index--){
      let child=next[index]
      if(!child){child=next[index]=createChild(node,values[index],index,example);child.attach(element,before)}
      else if(at<0||index!==stable[at])element.insertBefore(rootElement(child),before)
      else at--
      before=rootElement(child)
    }
    node.children=next;node.listData=value
    frame.children=[...next];frame.keys=newKeys
  }
  component._update=function(changes){
    const ownRender=Array.isArray(this._dataChanges)&&this._dataChanges.length>0
    const result=nativeUpdate.call(this,changes)
    if(ownRender)capture()
    return result
  }
  component._toPhase=function(phase){if(phase==='attached')capture();return nativePhase.call(this,phase)}
  return {dispose(){alive=false;for(const [node,frame]of frames)node._update=frame.update;frames.clear();component._update=nativeUpdate;component._toPhase=nativePhase},
    production_admission:false,source_hook_or_render_exception_protocol_proven:false,whole_artifact_proven:false}
}

