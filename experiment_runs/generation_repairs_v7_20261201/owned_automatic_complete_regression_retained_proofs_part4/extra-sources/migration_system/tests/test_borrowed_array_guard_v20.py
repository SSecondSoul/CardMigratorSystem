"""Only parameter-only early-return guards may separate borrow and copy."""
import unittest
import test_linear_reorder_v17 as linear
import test_borrowed_array_copy_v20 as borrowed


def before_guard(mode='spread'):
    return borrowed.copied(mode).replace("if(index<1)return;const borrowed=this.data.get('rows');",
        "const borrowed=this.data.get('rows');if(index<1)return;")


class BorrowedArrayGuardTests(unittest.TestCase):
    def rule(self,code,source=linear.SOURCE):return linear.LinearReorderTests().rule(source,code)

    def test_parameter_guard_between_single_use_borrow_and_copy_is_proven(self):
        for mode in ('spread','slice'):
            with self.subTest(mode=mode):
                code=before_guard(mode);result=self.rule(code)
                self.assertEqual(result['findings'],[])
                self.assertEqual(result['changes'],[])
                self.assertEqual(result['code'],code)

    def test_full_source_guard_and_binding_names_not_component_names_control_proof(self):
        code=before_guard().replace('rows','entries').replace('move','reorder')
        source=linear.SOURCE.replace('rows','entries').replace('move','reorder')
        self.assertEqual(self.rule(code,source)['findings'],[])
        for wrong in ('index<2','external(index)','this.data.get("flag")','(index=0)'):
            with self.subTest(wrong=wrong):self.assertTrue(self.rule(code.replace('index<1',wrong),source)['findings'])

    def test_effects_nonempty_returns_else_and_extra_alias_use_remain_rejected(self):
        for guard in ('if(index<1){outside();return;}', 'if(index<1)return 0;',
                'if(index<1)return;else outside();', 'if(index<1){outside(borrowed);return;}',
                'if(index<1)return;outside();'):
            with self.subTest(guard=guard):self.assertTrue(self.rule(before_guard().replace('if(index<1)return;',guard))['findings'])


if __name__=='__main__':unittest.main()
