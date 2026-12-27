import unittest
from chat_eos_qualification import qualify_chat_eos, CONTROLS

MARKER = "<E>"
LEGACY = 910
EOS = 911
PAD = LEGACY
SPECIALS = (LEGACY, EOS, 912)
# Character-level synthetic tokenizer with explicit special markers.
def encode(text):
    out=[]
    while text:
        if text.startswith(MARKER):
            out.append(EOS);text=text[len(MARKER):]
        elif text.startswith("<X>"):
            out.append(912);text=text[3:]
        else:
            out.append(ord(text[0]));text=text[1:]
    return out

def decode(ids):
    return "".join(MARKER if x==EOS else "<X>" if x==912 else chr(x) for x in ids)

def renderer(mode="valid"):
    def render(messages, gen, tokenize):
        s="".join(m["role"]+":"+m["content"]+MARKER+"\n" for m in messages if m["role"]!="assistant")
        if gen:
            s+="assistant:"
        else:
            value=messages[-1]["content"]
            if mode=="no_close":s+="assistant:"+value
            elif mode=="wrong_close":s+="assistant:"+value+"<X>"
            elif mode=="nonwhite_tail":s+="assistant:"+value+MARKER+"done"
            elif mode=="duplicate_terminal":s+="assistant:"+value+MARKER+MARKER
            elif mode=="altered_literal":s+="assistant:0"+MARKER
            elif mode=="prefix_mismatch":s+="bot:"+value+MARKER
            elif mode=="late_failure" and value==CONTROLS[-1]:s+="assistant:"+value
            else:s+="assistant:"+value+MARKER+"\n"
        if not tokenize:return s
        t=encode(s)
        if mode=="bad_prompt_ids" and gen:t[-1]=0
        if mode=="bad_full_ids" and not gen:t[-1]=0
        return t
    return render

def qualification(mode="valid", **overrides):
    args=dict(legacy_eos=(LEGACY,), declared_eos=EOS, pad_id=PAD,special_ids=SPECIALS,
             eos_text=MARKER,render=renderer(mode),encode=encode,decode=decode)
    args.update(overrides)
    return qualify_chat_eos(**args)

class TestQualification(unittest.TestCase):
    def test_valid(self):
        r=qualification()
        self.assertTrue(r.qualified);self.assertEqual(r.observed_controls,3)
        self.assertEqual(r.candidate_eos,(LEGACY,EOS))
    def test_already_declared(self):
        r=qualification(legacy_eos=(EOS,LEGACY))
        self.assertTrue(r.qualified);self.assertEqual(r.reason,"already_declared")
    def test_malformed_render(self):
        for mode in ("no_close","wrong_close","nonwhite_tail","duplicate_terminal","altered_literal","prefix_mismatch"):
            with self.subTest(mode=mode):self.assertFalse(qualification(mode).qualified)
    def test_bad_tokenization(self):
        for mode in ("bad_prompt_ids","bad_full_ids"):
            with self.subTest(mode=mode):self.assertFalse(qualification(mode).qualified)
    def test_late_failure_is_not_partial_success(self):
        r=qualification("late_failure")
        self.assertFalse(r.qualified);self.assertEqual(r.observed_controls,2);self.assertIsNone(r.candidate_eos)
    def test_metadata_invalid(self):
        for values in (dict(declared_eos=True),dict(legacy_eos=(LEGACY,LEGACY)),dict(pad_id=EOS),
                       dict(special_ids=(LEGACY,)),dict(eos_text="<X>"),dict(eos_text=" "),dict(legacy_eos=())):
            with self.subTest(values=values):self.assertFalse(qualification(**values).qualified)
    def test_callback_fault_and_boundedness(self):
        def fail(*args):raise ValueError("private content")
        for fn in (fail, lambda *args: "x"*16385,lambda *args: []):
            r=qualification(render=fn)
            self.assertFalse(r.qualified);self.assertNotIn("private",repr(r))
    def test_token_payload_control(self):
        # A colluding encoder may encode safe-looking literal as a control ID:
        # exact string inspection alone would incorrectly pass.
        def enc(text):
            v=encode(text)
            if text.endswith("731"+MARKER+"\n"):v[-5]=912
            return v
        def ren(messages,gen,tok):
            s=renderer()(messages,gen,False)
            return enc(s) if tok else s
        self.assertFalse(qualification(render=ren,encode=enc).qualified)

if __name__=="__main__":unittest.main()
