<template><main><button class="reset" @click="reset">reset</button><button class="append" @click="append">append</button><row-card :record="record"/><pre id="fault-events"></pre></main></template><script>(()=>{window.__v27Channels=[];
const record=(kind,error)=>{window.__v27Channels.push({kind,name:error?.name??'Error',message:error?.message??String(error)});const node=document.getElementById('fault-events');if(node)node.textContent=JSON.stringify(window.__v27Channels)};
window.addEventListener('unhandledrejection',event=>record('unhandledrejection',event.reason));
window.addEventListener('error',event=>record('error',event.error));
const original=Storage.prototype.setItem;let remaining=1;
Storage.prototype.setItem=function(key,value){if(remaining>0){remaining--;throw new DOMException('V27StorageFailure','QuotaExceededError')}return original.call(this,key,value)};})();


const Row={props:['record'],template:`<section><p>{{record.notes?record.notes.length:0}}</p></section>`};
module.exports={components:{'row-card':Row},data(){const record={id:1,notes:[]};return {record,rows:[record]}},watch:{rows:{deep:true,handler(){localStorage.setItem('v75','x')}}},methods:{reset(){this.record.notes=['reset']},append(){this.record.notes=this.record.notes||[];this.record.notes.push('one')}}}</script>