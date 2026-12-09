"""Computed lowering must not capture callback names, globals or dotted keys."""
import unittest
import test_native_computed_class_v19 as computed


class ComputedCaptureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        computed.ComputedClassTests.setUpClass()
        cls.fixture=computed.ComputedClassTests()

    def refuse(self,source,target):
        result=self.fixture.helper.norm(source,target)
        self.assertNotIn(computed.RULE,[c['rule'] for c in result['changes']])

    def test_instance_fields_are_not_equal_to_bare_global_identifiers(self):
        source,target=self.fixture.pair()
        self.refuse(source,target.replace('this.data.get("rows").indexOf(this.data.get("selected"))','rows.indexOf(selected)'))

    def test_callback_parameter_does_not_capture_component_field_with_the_same_name(self):
        source,target=self.fixture.pair()
        source=source.replace('this.rows.indexOf(this.selected)','this.rows.find(selected=>selected.id===this.selected)')
        target=target.replace('this.data.get("rows").indexOf(this.data.get("selected"))','this.data.get("rows").find(selected=>selected.id===selected)')
        self.refuse(source,target)

    def test_literal_dotted_property_is_not_a_san_data_path(self):
        source,target=self.fixture.pair()
        source=source.replace("selected:'none'","selected:'none','dotted.key':0").replace('this.rows.indexOf(this.selected)',"this['dotted.key']")
        target=target.replace('this.data.get("rows").indexOf(this.data.get("selected"))',"this.data.get('dotted.key')")
        self.refuse(source,target)


if __name__=='__main__':
    unittest.main()
