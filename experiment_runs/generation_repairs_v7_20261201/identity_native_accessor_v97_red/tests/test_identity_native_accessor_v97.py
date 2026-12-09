"""The native Data.get callee must retain loop-scoped dynamic indexes."""
import unittest
import test_identity_owner_runtime_v96 as helpers


class IdentityNativeAccessorTests(unittest.TestCase):
    def test_loop_scoped_dynamic_index_is_evaluated_by_native_san_not_owner_prefetch(self):
        source='''<template><main><button class="step" @click="step">step</button><p v-for="row in rows" :key="row.id">{{totals[row.id]}}</p></main></template><script>
module.exports={data(){return {rows:[{id:'a'},{id:'b'}],values:{a:10,b:20}}},computed:{totals(){return this.values}},methods:{step(){this.values.a++}}}</script>'''
        target='''<template><main><button class="step" on-click="step">step</button><p s-for="row in rows trackBy row.id">{{totals[row.id]}}</p></main></template><script>const san=require('san');'''+helpers.runtime()+'''
module.exports=san.defineComponent({initData(){this.__group='''+helpers.make_group()+''';this.__group.prepare(this,{fields:['rows','values'],owned_fields:['rows','values'],nested_fields:['values'],computed:{totals:c=>c.root('values')},observe(c){for(const row of c.iterate(c.root('rows')))c.get(c.root('totals'),c.get(row,'id'))}});return {rows:[{id:'a'},{id:'b'}],values:{a:10,b:20}}},
computed:{totals(){return this.data.get('values')}},inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose();this.__group.dispose()},step(){this.data.set('values.a',this.data.get('values.a')+1)}})</script>'''
        case=helpers.IdentityOwnerRuntimeTests('test_watchers_preserve_enqueue_order_not_declaration_order')
        case.check(source,target,[{'name':'dynamic-index-after-owned-mutation','type':'click','selector':'.step'}])


if __name__=='__main__':unittest.main()
