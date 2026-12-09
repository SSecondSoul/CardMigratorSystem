<template><main><b>{{parentValue}}</b><row-view @bump="bump"/><pre id="fault-events"></pre></main></template><script>(()=>{window.__v27Channels=[];
const record=(kind,error)=>{window.__v27Channels.push({kind,name:error?.name??'Error',message:error?.message??String(error)});const node=document.getElementById('fault-events');if(node)node.textContent=JSON.stringify(window.__v27Channels)};
window.addEventListener('unhandledrejection',event=>record('unhandledrejection',event.reason));
window.addEventListener('error',event=>record('error',event.error));
const original=Storage.prototype.setItem;let remaining=1;
Storage.prototype.setItem=function(key,value){if(remaining>0){remaining--;throw new DOMException('V27StorageFailure','QuotaExceededError')}return original.call(this,key,value)};})();


const Row={data(){return {local:0}},watch:{local(){localStorage.setItem('v92','x')}},methods:{step(){this.local++;this.$emit('bump');this.local++;this.$emit('bump')}},template:`<section><button class="step" @click="step">step</button><p>{{local}}</p></section>`};
module.exports={components:{'row-view':Row},data(){return {parentValue:0}},methods:{bump(){this.parentValue++}}}</script>