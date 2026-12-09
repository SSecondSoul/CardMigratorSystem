<template><main><button class="recover" @click="recover">recover</button><edit-form v-if="visible" @save="save"/><p>{{visible}}|{{saved}}|{{trace}}</p><pre id="fault-events"></pre></main></template><script>(()=>{window.__v27Channels=[];
const record=(kind,error)=>{window.__v27Channels.push({kind,name:error?.name??'Error',message:error?.message??String(error)});const node=document.getElementById('fault-events');if(node)node.textContent=JSON.stringify(window.__v27Channels)};
window.addEventListener('unhandledrejection',event=>record('unhandledrejection',event.reason));
window.addEventListener('error',event=>record('error',event.error));
const original=Storage.prototype.setItem;let remaining=1;
Storage.prototype.setItem=function(key,value){if(remaining>0){remaining--;throw new DOMException('V27StorageFailure','QuotaExceededError')}return original.call(this,key,value)};})();

const Form={data(){return {draft:'one'}},computed:{normalized(){return this.draft.trim().toUpperCase()}},template:`<section><input class="draft" v-model="draft"/><b>{{normalized}}</b><button class="save" @click="submit">save</button></section>`,methods:{submit(){this.$emit('save',this.draft);this.draft='reset'}}};
module.exports={components:{'edit-form':Form},data(){return {visible:true,saved:'',state:{n:0},trace:''}},watch:{state:{deep:true,handler(){this.persist()}}},methods:{
save(value){this.saved=value;this.state={n:this.state.n+1};this.visible=false},recover(){this.state={n:this.state.n+1}},
persist(){this.trace+='before;';localStorage.setItem('v47',JSON.stringify(this.state));this.trace+='after;'}}}</script>