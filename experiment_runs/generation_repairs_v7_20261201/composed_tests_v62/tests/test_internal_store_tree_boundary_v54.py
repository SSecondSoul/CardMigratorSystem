"""An inline child's Source parent lookup is still an internal observer."""
import unittest
from test_internal_store_observation_staging_v50 import SOURCE,TARGET,propose


class InternalStoreTreeBoundaryTests(unittest.TestCase):
    def test_child_parent_computed_reader_is_not_an_unobserved_parent_store(self):
        source=SOURCE.replace('this.visible++','this.visible=this.visible+1')
        source=source.replace('<script>',"<script>const Child={template:'<i>{{value}}</i>',computed:{value(){return this.$parent.cache.one}}};")
        source=source.replace('module.exports={','module.exports={components:{child:Child},')
        self.assertNotIn('cache',{r['field'] for r in propose(source,TARGET)['proofs']})

    def test_child_template_parent_reader_is_not_an_unobserved_parent_store(self):
        source=SOURCE.replace('this.visible++','this.visible=this.visible+1')
        source=source.replace('<script>',"<script>const Child={template:'<i>{{$parent.cache.one}}</i>'};")
        source=source.replace('module.exports={','module.exports={components:{child:Child},')
        self.assertNotIn('cache',{r['field'] for r in propose(source,TARGET)['proofs']})

    def test_independent_child_data_with_same_field_name_is_not_a_parent_observer(self):
        source=SOURCE.replace('this.visible++','this.visible=this.visible+1')
        source=source.replace('<script>',"<script>const Child={template:'<i>{{cache.one}}</i>',data(){return {cache:{one:7}}}};")
        source=source.replace('module.exports={','module.exports={components:{child:Child},')
        self.assertIn('cache',{r['field'] for r in propose(source,TARGET)['proofs']})


if __name__=='__main__':unittest.main()
