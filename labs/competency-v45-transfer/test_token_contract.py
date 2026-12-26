import unittest
from paired_run import terminal
from frozen_transfer import paired_scores
from token_contract import decode_evidence


class TestTokenContract(unittest.TestCase):
    eos = [90, 91]
    pad = 0
    special = [0, 80, 81, 90, 91]

    def decode(self, ids):
        return "".join(str(i) for i in ids if i not in self.special)

    def candidate(self, seq, pad=None):
        return decode_evidence(seq, self.eos, self.pad if pad is None else pad,
                               16, self.special, self.decode)

    def test_lossy_baseline_false_acceptance(self):
        for seq in ([80,7,90], [7,80,90], [7,0,90], [81,7,80,90]):
            with self.subTest(seq=seq):
                ids, complete, n = terminal(seq, self.eos, self.pad, 16)
                self.assertEqual((self.decode(ids), complete), ("7", True))
                out, count = self.candidate(seq)
                self.assertEqual(out, dict(text="", complete=False))
                self.assertEqual(count, n)

    def test_normal_and_terminal_padding(self):
        for seq in ([7,90], [7,91,0,0], [1,2,90]):
            ids, complete, count = terminal(seq,self.eos,self.pad,16)
            self.assertEqual(self.candidate(seq), (dict(text=self.decode(ids), complete=complete),count))
        self.assertEqual(self.candidate([7,90,90],pad=90),
                         (dict(text="7",complete=True),2))

    def test_missing_eos(self):
        self.assertEqual(self.candidate([7]),(dict(text="7",complete=False),1))
        self.assertEqual(self.candidate([7,80]),(dict(text="",complete=False),2))

    def test_pad_not_in_special_list(self):
        out,n=decode_evidence([7,2,90],[90],2,16,[],lambda _: "7")
        self.assertEqual((out,n),(dict(text="",complete=False),3))

    def test_structure_rejected(self):
        for seq in ([7,90,80], [], [7,True], [7]*17):
            with self.subTest(seq=seq), self.assertRaises(ValueError):
                self.candidate(seq)

    def test_invalid_contract(self):
        for eos,pad,special in (([],0,[]),([True],0,[]),([90],True,[]),([90],0,[-1])):
            with self.subTest(eos=eos,pad=pad,special=special), self.assertRaises(ValueError):
                decode_evidence([7,90],eos,pad,16,special,self.decode)
        with self.assertRaises(ValueError):
            decode_evidence([7,90],[90],0,16,[],lambda _: 7)

    def test_same_paired_scoring_path(self):
        rows=[dict(id="r",family="execute",answer="7")]
        ids,complete,_=terminal([80,7,90],self.eos,self.pad,16)
        base=[dict(id="r",text=self.decode(ids),complete=complete)]
        out,_=self.candidate([80,7,90])
        result=paired_scores(rows,base,[dict(id="r",**out)])["execute"]
        self.assertEqual((result["baseline"], result["candidate"],result["regressions"],
                         result["candidate_incomplete"]),(1,0,1,1))


if __name__ == "__main__":
    unittest.main()
