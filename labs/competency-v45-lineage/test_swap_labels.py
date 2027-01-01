import itertools
import re
import unittest

from swap_choice import make_rows
from swap_labels import bounds, labelled_rows, run_labels

XS = [0x12340000, 0xDEAD0021, 0x0001FFFF, 0xFFFEABCD, 1, 0xFEDC1234, 0x70001234, 0x9999AAAA]
PRIOR = {v:dict(robust=2) for v in ("baseline","candidate")}


def simulate(policy):
    def generate(v, prompts):
        out = []
        for prompt in prompts:
            fields = re.findall(r"(HIGH|LOW)=([0-9A-F]{4})", prompt)
            value, done = policy(v, fields)
            out.append(dict(complete=done, text=value))
        return out, dict(total_ms=1, first_step_ms=.1, tokens=20)
    return run_labels(XS,labelled_rows(XS),generate,lambda:None,PRIOR)


class Labels(unittest.TestCase):
    def test_only_change(self):
        xs = [(i<<16) | (65535-i) for i in range(256)]
        before = [r for r in make_rows(xs) if r["mode"] != "copy"]
        rows = labelled_rows(xs)
        self.assertEqual(len(rows),512)
        for i,(r,b) in enumerate(zip(rows,before)):
            p = r["prompt"]
            self.assertEqual(dict(r,prompt=p.replace("HIGH=","").replace("LOW=","")),b)
            high,low = divmod(xs[i//2], 65536)
            self.assertIn(f"0x{xs[i//2]:08X}",p)
            self.assertIn(f"HIGH={high:04X}",p)
            self.assertIn(f"LOW={low:04X}",p)
            self.assertEqual(r["position"],int(p.index("LOW=")>p.index("HIGH=")))
            self.assertEqual(r["answer"],f"{low:04X}")

    def test_classification(self):
        for a,b in itertools.product(range(6),repeat=2):
            def policy(v,fields):
                label = dict(fields)["LOW"]
                k = a if fields[0][0]=="LOW" else b
                return (label,dict(fields)["HIGH"],"FACE",label+" ","",label)[k], k!=5
            for c in simulate(policy)["scores"].values():
                self.assertEqual(c["robust"],8*(a==b==0))
                self.assertEqual(c["always_left"],8*((a,b)==(0,1)))
                self.assertEqual(c["always_right"],8*((a,b)==(1,0)))
                self.assertEqual(c["always_other"],8*(a==b==1))
                self.assertEqual(c["outside_menu"],8*(max(a,b)>1))
                self.assertEqual(c["right_missing"],8*(b==5))

    def test_paired(self):
        def policy(v,fields):
            return (fields[0][1] if v=="baseline" else dict(fields)["LOW"]),True
        r = simulate(policy)
        self.assertEqual(r["changes"],{"gain":8})
        self.assertEqual(r["vs_original"]["candidate"],dict(gains=[6,6],losses=[0,0]))
        self.assertEqual(r["scores"]["baseline"]["always_left"],8)

    def test_bounds_exhaustive(self):
        for n in range(1,8):
            observed = {}
            for a,b in itertools.product(range(1<<n),repeat=2):
                k = (a.bit_count(),b.bit_count())
                observed.setdefault(k,[]).append(((b&~a).bit_count(),(a&~b).bit_count()))
            for k,items in observed.items():
                gains,losses = zip(*items)
                self.assertEqual(bounds(n,*k),dict(gains=[min(gains),max(gains)],
                                                  losses=[min(losses),max(losses)]))

    def test_guardrails(self):
        for v in (True, -1, 9, 4.0):
            with self.assertRaises(ValueError):
                bounds(8,v,1)
        rows = labelled_rows(XS)
        with self.assertRaises(ValueError):
            run_labels(XS,rows[::-1],None,lambda:None,PRIOR)
        for t,n,length in ((float("nan"),4,4),(1,3,4),(1,4,3),(.01,4,4)):
            with self.assertRaises(ValueError):
                run_labels(XS,rows,lambda *_:([{}]*length,
                           dict(total_ms=t,first_step_ms=.1,tokens=n)),lambda:None,PRIOR)
        def pause():
            raise InterruptedError
        with self.assertRaises(InterruptedError):
            run_labels(XS,rows,None,pause,PRIOR)

    def test_numeric_contract(self):
        for fmt in ("LOW", "LOW={}", "HIGH={}", "0x{}", "[{}]", " {}", "{}\n", ""):
            with self.subTest(fmt=fmt):
                r = simulate(lambda v,p:(fmt.format(dict(p)["LOW"]),True))
                for c in r["scores"].values():
                    self.assertEqual(c["left_format"],8)
                    self.assertEqual(c["right_format"],8)
                    self.assertEqual(c["robust"],0)
        valid = simulate(lambda v,p:(dict(p)["LOW"],True))
        for c in valid["scores"].values():
            self.assertEqual(c["robust"],8)
            self.assertEqual(c["outside_menu"],0)

    def test_strict_form(self):
        from swap_labels import response_form, inspect_formats
        row = labelled_rows(XS)[0]
        for raw, expected in (("LOW","name_LOW"),("HIGH","name_HIGH"),
                              ("LOW=0000","assignment_LOW"),("HIGH=1234","assignment_HIGH"),
                              ("LOW=1234","other_format"),("0000","exact"),
                              ("1234","distractor"),("","empty"),("LOW ","other_format")):
            self.assertEqual(response_form(row,dict(complete=True,text=raw)),expected)
            self.assertEqual(response_form(row,dict(complete=False,text=raw)),"missing")
        def fake(v,prompts):
            return [dict(complete=True,text="LOW" if "LOW=" in p else
                         re.search(r"0x[A-F0-9]{4}([A-F0-9]{4})",p)[1]) for p in prompts], dict(
                         total_ms=2, first_step_ms=.1,tokens=16)
        for counts in inspect_formats(XS,fake,lambda:None)["scores"].values():
            self.assertEqual(counts, {"original":{"exact":16},"labels":{"name_LOW":16}})
        with self.assertRaises(ValueError):
            inspect_formats(XS[:4],None,None)
