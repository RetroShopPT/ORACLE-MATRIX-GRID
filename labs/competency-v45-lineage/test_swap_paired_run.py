import unittest
from swap_paired_run import run, triplet, build, diagnose


class TestPairing(unittest.TestCase):
    def setUp(self):
        self.xs = list(range(1,9))
        self.rows = build(self.xs)
        self.answers = {r["prompt"]:r["answer"] for r in self.rows}
        self.calls = []

    def generate(self, variant, prompts):
        self.calls.append(variant)
        out = [dict(complete=True, text=self.answers[p]) for p in prompts]
        if variant == "candidate" and "high" in prompts[0]:
            out[0]["complete"] = False
        return out, dict(total_ms=5, first_step_ms=1, tokens=9)

    def test_variant_leak(self):
        for x in range(1,129):
            rows = build([x])
            a = [r["answer"] for r in rows]
            b = [a[0],a[1],"1"]
            self.assertFalse(diagnose(x,*b)["assisted_correct"])
            self.assertTrue(diagnose(x,b[0],b[1],a[2])["assisted_correct"])
            tagged = [("candidate" if i<2 else "baseline", r["prompt"],
                       dict(complete=True,text=r["answer"])) for i,r in enumerate(rows)]
            with self.assertRaises(ValueError):
                triplet(x,"candidate",tagged)

    def test_paired(self):
        result = run(self.xs,self.rows,self.generate,lambda:None)
        self.assertEqual(self.calls,["baseline"]*3+["candidate"]*6+["baseline"]*3)
        self.assertEqual(result["scores"]["candidate"]["direct_correct"],8)
        self.assertEqual(result["scores"]["candidate"]["first_high"],2)
        self.assertEqual(result["changes"]["assisted"]["regression"],2)
        self.assertEqual(result["generation"]["baseline"]["assisted"]["total_ms"]["p50"],10)
        self.assertNotIn("prompt",str(result))

    def test_no_partial_or_reordered(self):
        for rows in (self.rows[:-1],self.rows[::-1]):
            with self.assertRaises(ValueError):
                run(self.xs,rows,self.fail,self.fail)
        with self.assertRaises(ValueError):
            run(self.xs,self.rows,self.fail,self.fail,3)

    def test_malformed(self):
        for issue in ("time","short","flag"):
            def bad(v,p):
                out, t = self.generate(v,p)
                if issue=="time": t["total_ms"]=float("nan")
                if issue=="short": out.pop()
                if issue=="flag": out[0]["complete"]=1
                return out,t
            with self.assertRaises(ValueError):
                run(self.xs,self.rows,bad,lambda:None)

    def test_interrupt(self):
        def stop():
            if len(self.calls)==11: raise RuntimeError("interrupted")
        with self.assertRaises(RuntimeError):
            run(self.xs,self.rows,self.generate,stop)
        self.assertEqual(len(self.calls),11)

    def test_change_attribution(self):
        def simulate(variant,prompts):
            out, t = self.generate("baseline",prompts)
            for i, item in enumerate(out):
                if variant == "baseline" and i==1 and "After" in prompts[i]:
                    item["text"] = "0"
                if variant == "candidate" and i==2 and "low" in prompts[i]:
                    item["text"] = "65536"
            return out, t
        m = run(self.xs, self.rows,simulate,lambda:None)
        self.assertEqual(m["changes"]["direct"]["gain"], 2)
        self.assertEqual(m["changes"]["assisted"]["regression"], 2)
        self.assertEqual(m["scores"]["candidate"]["first_low"], 2)
        self.assertEqual(m["scores"]["candidate"]["direct_only"], 2)
        self.assertEqual(m["scores"]["baseline"]["assisted_only"], 2)

    def test_reject_swapped_component(self):
        tagged = [("baseline", r["prompt"], dict(complete=True, text=r["answer"]))
                  for r in self.rows[:3]]
        tagged[1], tagged[2] = tagged[2], tagged[1]
        with self.assertRaises(ValueError):
            triplet(1,"baseline",tagged)

    def test_combined_percentile_uses_paired_batches(self):
        def generate(v,p):
            out,t = self.generate("baseline",p)
            costly = ("low" in p[0]) == ("w0=1," in p[0])
            return out, dict(t,total_ms=100 if costly else 5)
        times = run(self.xs,self.rows,generate,lambda:None)["generation"]["baseline"]
        self.assertEqual(times["assisted"]["total_ms"]["p95"],105)
        self.assertEqual(sum(times[k]["total_ms"]["p95"] for k in ("low","high")),200)
