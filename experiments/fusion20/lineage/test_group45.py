import json
import tempfile
import unittest
from pathlib import Path
import group45 as g
from ancestral_overlap import projection

class Group45Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.excluded=g.reference_index([])
        cls.pool=g.make_pool(cls.excluded)
        cls.baseline,cls.grouped=g.split_rows(cls.pool)
        cls.final=g.unique(cls.grouped)
    def test_deterministic(self):
        self.assertEqual(self.pool,g.make_pool(self.excluded))
    def test_same_pool_same_counts(self):
        self.assertEqual({s:len(x) for s,x in self.baseline.items()},{"train":120,"validation":40,"test":40})
        self.assertEqual({s:len(x) for s,x in self.grouped.items()},{"train":120,"validation":40,"test":40})
        self.assertEqual({r["id"] for rows in self.baseline.values() for r in rows},
                         {r["id"] for rows in self.grouped.values() for r in rows})
    def test_row_baseline_leaks_all_group_targets(self):
        m=g.cross(self.baseline)
        self.assertEqual(m["validation"]["group_hits"],40)
        self.assertEqual(m["test"]["group_hits"],40)
        self.assertGreater(m["validation"]["projection"]["projected_hits"]+m["test"]["projection"]["projected_hits"],0)
    def test_grouped_disjoint(self):
        m=g.cross(self.grouped)
        for v in m.values():
            self.assertEqual(v["group_hits"],0)
            self.assertEqual(v["projection"]["union_hits"],0)
            self.assertEqual(v["numeric_projection"],0)
    def test_dedup_and_group_coverage(self):
        self.assertEqual({s:len(x) for s,x in self.final.items()},{"train":84,"validation":28,"test":28})
        g.validate(self.final)
    def test_exclude_known_selection_fails_closed(self):
        with self.assertRaises(ValueError):
            g.make_pool(g.reference_index([self.pool[0]]))
    def test_exclude_operand_reselects(self):
        r=next(r for r in self.pool if r["family"]=="execute")
        exclude=g.reference_index([r])
        pool=g.make_pool(exclude)
        self.assertEqual(g.exposure(pool,exclude)["projected"],0)
    def test_unknown_projection_rejected(self):
        bad={s:list(rows) for s,rows in self.final.items()}
        bad["test"][0]=dict(bad["test"][0],prompt="unknown")
        with self.assertRaises(ValueError):g.validate(bad)
    def test_duplicate_or_cross_group_rejected(self):
        bad={s:list(rows) for s,rows in self.final.items()}
        bad["test"][0]=bad["train"][0]
        with self.assertRaises(ValueError):g.validate(bad)
    def test_changed_label_rejected_for_duplicate(self):
        found={}
        for r in self.grouped["train"]:
            k=projection(r)
            if k in found:
                other=found[k]
                bad={s:list(rows) for s,rows in self.grouped.items()}
                bad["train"]=[dict(v,answer="9") if v["id"]==r["id"] else v for v in bad["train"]]
                with self.assertRaises(ValueError):g.unique(bad)
                return
            found[k]=r
        self.fail("no repeated selection")
    def test_immutable_pack_hashes_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"pack"
            meta=dict(schema=1,seed=g.SEED,groups={s:list(v) for s,v in g.GROUPS.items()},
                generator_sha256=g.file_sha(g.__file__),reference_sha256=g.file_sha(g.HERE/"reference_group45.c"))
            m=g.write_pack(out,self.final,meta)
            self.assertEqual(m,g.verify_pack(out))
            with self.assertRaises(FileExistsError):g.write_pack(out,self.final,meta)
            p=out/"test.jsonl";p.write_bytes(p.read_bytes()+b" ")
            with self.assertRaises(ValueError):g.verify_pack(out)
    def test_math_boundary(self):
        self.assertEqual(g.expected(0,0xffffffff,1),0)
        self.assertEqual(g.expected(1,0,1),0xffffffff)
        self.assertEqual(g.expected(6,0x12345678,0xff),0x123456ff)
        self.assertEqual(g.expected(8,0x12348000,0),0xffff8000)
        self.assertEqual(g.expected(5,0xabcdef01,0),0xef01abcd)

if __name__=="__main__":
    unittest.main()
