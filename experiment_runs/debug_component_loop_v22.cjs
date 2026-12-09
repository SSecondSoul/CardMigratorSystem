// Development-only runtime probe; evaluate supplied test SFC in an isolated browser.
module.exports=async function(input,require){
 const fs=require('fs'),puppeteer=require('module').createRequire(input.browserPackage)('puppeteer-core'),{parse}=require('@vue/compiler-sfc');
 const parts=parse(input.code).descriptor,browser=await puppeteer.launch({executablePath:input.executable,headless:true});
 try{
  const page=await browser.newPage();await page.setRequestInterception(true);page.on('request',request=>request.abort());
  await page.setContent('<div id="mount"></div>');
  await page.addScriptTag({content:fs.readFileSync(require.resolve('san/dist/san.dev.js'),'utf8')});
  await page.evaluate(({script,template})=>{
   const module={exports:{}};new Function('require','module',script)(()=>san,module);
   const C=module.exports;C.template=template;C.prototype.template=template;window.__probe=new C();__probe.attach(document.querySelector('#mount'));
  },{script:parts.script.content,template:parts.template.content});
  const read=()=>page.evaluate(()=>{
   const out=[];function visit(n,depth=0){if(depth>12)return;
    out.push({type:n.nodeType,count:n.data?.get('count'),item:n.data?.get('item'),
     list:n.listData,getKey:typeof n.aNode?._gfk,param:n.param,for:n.aNode?.directives?.for});
    for(const c of n.children??[])visit(c,depth+1);}
   visit(__probe);return {dom:document.querySelector('#mount').innerHTML,nodes:out};
  });
  const snapshots=[await read()];
  await page.click('.row');await new Promise(resolve=>setTimeout(resolve,40));snapshots.push(await read());
  await page.click('.swap');await new Promise(resolve=>setTimeout(resolve,40));snapshots.push(await read());
  return snapshots;
 }finally{await browser.close();}
};
