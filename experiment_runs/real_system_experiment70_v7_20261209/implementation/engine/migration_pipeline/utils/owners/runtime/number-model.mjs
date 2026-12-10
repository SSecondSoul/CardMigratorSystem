// Vue's implicit number-input conversion applies to DOM model writes, not
// arbitrary business writes to the same state. No public-instance proxy.
export function coerceNativeNumberModel(component,data,keys,value,option,paths){
  if(!paths?.some(path=>path.length===keys.length&&path.every((part,index)=>String(part)===keys[index])))return value
  const target=option?.target,element=target?.node
  if(target?.prop!=='value'||!element||element.tagName!=='input'||element.el?.type!=='number'
    ||typeof value!=='string'||element.el.value!==value)return value
  if(element!==component&&(element.nodeType!==4||element.owner!==component||element.scope!==data))return value
  const binding=element.aNode?.props?.find(prop=>prop.name==='value'&&prop.x)
  if(binding?.expr?.type!==4||binding.expr.paths.length!==keys.length
    ||binding.expr.paths.some((part,index)=>![1,2].includes(part.type)||String(part.value)!==keys[index]))return value
  // Membership, not a caller-forged node-shaped object, establishes provenance.
  const stack=[component,...component.children??[]],seen=new Set();let found=false
  if(component._rootNode)stack.push(component._rootNode)
  while(stack.length){const node=stack.pop();if(!node||seen.has(node))continue;seen.add(node)
    if(node===element){found=true;break}
    if(node.nodeType===5&&node!==component)continue
    for(const child of node.children??[])stack.push(child)
  }
  if(!found)return value
  const number=Number.parseFloat(value)
  return Number.isNaN(number)?value:number
}

