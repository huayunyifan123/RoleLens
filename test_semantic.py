import unittest
import semantic as s


class Ranking(unittest.TestCase):
    def test_overlap(self):
        rows = s.combine([4.,3.,0.],[.1,.7,.9])
        self.assertEqual(rows[0]["id"],1)
        self.assertAlmostEqual(rows[0]["rrf"],2/62)

    def test_order_and_original_ids(self):
        rows = s.combine([1.,0.,3.],[0.,0.,0.])
        hits = s.finish("question",["a","b","c"],rows,lambda q,p:[-9,4])
        self.assertEqual([r["id"] for r in hits],[0])
        self.assertNotIn("logit",rows[0])

    def test_invalid(self):
        for values in [[],[float("nan")]]:
            with self.assertRaises(ValueError):
                s.combine([1.],values)
        with self.assertRaises(ValueError):
            s.finish("query",["x"],[{"id":0}],lambda q,p:[])

    def test_empty(self):
        self.assertEqual(s.search("磁盘",[]),[])
        self.assertEqual(s.combine([0.],[.2]),[])
        with self.assertRaises(ValueError):
            s.search("x",["x"]*257)


    def test_app_adapter(self):
        import os
        from pathlib import Path
        from unittest.mock import patch
        hit = dict(id=1, bm=2., cos=.9, rrf=.03, logit=3.)
        with patch.object(s,"search",return_value=[hit]):
            if Path("knowledge.py").exists():
                import knowledge
                with patch.dict(os.environ,NT_NEURAL="1"):
                    refs=knowledge.rank([("a","L1","甲","{}"),("b","L4","乙","{}")],"例子")
                    self.assertEqual(refs[0]["text"],"乙")
                    self.assertEqual(refs[0]["loc"],"L4")
            else:
                from test_agents import HTTPTests
                import json
                HTTPTests.setUpClass()
                try:
                    status,body=HTTPTests().http("/api/semantic",dict(query="例子",docs=["甲","乙"]))
                    self.assertEqual(status,200)
                    self.assertEqual(json.loads(body)["hits"],[hit])
                finally:
                    HTTPTests.tearDownClass()
