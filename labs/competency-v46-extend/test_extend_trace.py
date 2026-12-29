"""Synthetic original sequences; C bit-serial qualification is separate."""
import random
import unittest
from extend_trace import proposal_trace,verify_trace,final_only,MAX_STEPS
from extended_ccr import extended_ccr

def make_cases(count=512,seed=2026122903):
    rng=random.Random(seed)
    for i in range(count):
        regs=tuple(rng.getrandbits(32) for _ in range(8))
        # Deliberately cover zero, all ones, narrow sign boundaries and aliasing.
        boundary=(0,1,0x7f,0x80,0xff,0x7fff,0x8000,0xffff,0x7fffffff,0x80000000,0xffffffff)
        if i%2==0:
            regs=tuple((rng.getrandbits(16)<<16 | rng.choice(boundary))&0xffffffff for _ in range(8))
        flags=tuple(rng.randrange(2) for _ in range(5))
        n=4+i%5
        program=tuple(("SUBX" if (i+j)%2 else "ADDX",(8,16,32)[(i+j)%3],
                 (a:=rng.randrange(8)),a if j%3==0 else rng.randrange(8)) for j in range(n))
        yield (regs,flags),program


def mutate(trace,step,slot):
    out=list(trace)
    regs,flags=out[step]
    if slot<8:
        vals=list(regs); vals[slot]^=1<<(31 if slot%2 else 0)
        out[step]=(tuple(vals),flags)
    else:
        vals=list(flags); vals[slot-8]^=1
        out[step]=(regs,tuple(vals))
    return tuple(out)


class TraceTests(unittest.TestCase):
    def test_valid_alias_and_boundaries(self):
        for state,program in make_cases():
            trace=proposal_trace(state,program)
            self.assertTrue(final_only(state,program,trace))
            self.assertTrue(verify_trace(state,program,trace)["verified"])

    def test_hidden_and_final_divergence(self):
        for i,(state,program) in enumerate(make_cases(128)):
            trace=proposal_trace(state,program)
            for k in (0,len(trace)//2,len(trace)-1):
                slot=i%13
                bad=mutate(trace,k,slot)
                result=verify_trace(state,program,bad)
                self.assertEqual(result["first_step"],k)
                self.assertEqual(result["fields"],(f"D{slot}" if slot<8 else ("X","N","Z","V","C")[slot-8],))
                self.assertFalse(result["verified"])
                self.assertEqual(final_only(state,program,bad),k<len(trace)-1)

    def test_first_not_last_multiple_faults(self):
        initial,program=next(make_cases(1))
        trace=proposal_trace(initial,program)
        bad=mutate(mutate(trace,0,9),len(trace)-1,3)
        self.assertEqual(verify_trace(initial,program,bad),{"verified":False,"first_step":0,"fields":("N",)})

    def test_real_state_reconvergence(self):
        # A wrong N after the first instruction cannot influence the next
        # ADDX arithmetic; its flags are overwritten. Same final state.
        initial=((0,1,0,0,0,0,0,0),(0,0,1,0,0))
        program=(("ADDX",8,1,0),("SUBX",8,1,0))
        trace=proposal_trace(initial,program)
        wrong_state=mutate(trace,0,9)[0]
        bad=(wrong_state,)+proposal_trace(wrong_state,program[1:])
        self.assertEqual(trace[-1],bad[-1])
        self.assertTrue(final_only(initial,program,bad))
        self.assertEqual(verify_trace(initial,program,bad)["fields"],("N",))

    def test_register_write_and_sticky_z(self):
        initial=((0xff,0x12345600,0,0,0,0,0,0),(1,0,1,0,0))
        program=(("ADDX",8,0,1),("SUBX",8,1,1))
        t=proposal_trace(initial,program)
        self.assertEqual(t[0][0][1],0x12345600)
        self.assertEqual(t[0][1],(1,0,1,0,1))
        self.assertEqual(t[1][0][1],0x123456ff)
        self.assertEqual(t[1][1][2],0)
        self.assertTrue(verify_trace(initial,program,t)["verified"])

    def test_malformed_and_bounds(self):
        initial,program=next(make_cases(1));trace=proposal_trace(initial,program)
        for bad in ((),trace[:-1],trace+(trace[-1],),None,[((),())]*len(trace),
                    ((tuple([True]+list(trace[0][0][1:])),trace[0][1]),)+trace[1:]):
            for f in (final_only,verify_trace):
                with self.assertRaises(ValueError):f(initial,program,bad)
        for bad in ((),program*(MAX_STEPS+1),(("ADD",8,1,2),),(("ADDX",True,1,2),),
                    (("ADDX",8,8,2),),(("ADDX",8,False,2),)):
            with self.assertRaises(ValueError):proposal_trace(initial,bad)

    def test_input_not_modified(self):
        initial,program=next(make_cases(1))
        trace=proposal_trace(initial,program)
        old=repr((initial,program,trace))
        verify_trace(initial,program,trace)
        self.assertEqual(repr((initial,program,trace)),old)

if __name__=="__main__":unittest.main()
