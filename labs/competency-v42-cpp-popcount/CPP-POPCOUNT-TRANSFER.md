# C++ v42 — paired numerical retention

A read-only lineage audit and paired evaluation for inherited experimental adapters.
This is not a training change, promotion, C++ code-generation benchmark or runtime dispatch.

## Method and evidence (02 Jan 2027, isolated Windows evaluation)

- Parent 6410 vs candidate 6650, same Qwen2.5-Coder-1.5B Instruct NF4 base revision, inference parameters, node and six alternating four-item batches.
- Four verified adapter generations, 400 checked labels; 320 training presentations, 308 unique effective keys, eight native popcount training rows. Candidate's internal 10-item test has one effective overlap with the known lineage training set (validation zero). No claim of pretraining disjointness.
- Screened 180,000 v42 rows, including 1,500 C++ native rows and 1,489 distinct XOR masks, plus practice queue. Evaluation uses 12 unseen masks, each with two equivalent operand representations (24 responses). Same mask on both sides of XOR leaves the mask invariant. Private panel, seed and training rows are not committed.
- Independent C++20 std::popcount and a bit-by-bit loop agreed on 241 synthetic cases (192 proposal cases and 49 boundary controls), tool verification 24/24.
- Parent 4/24 exact; candidate 3/24 exact (zero wins, one loss, no invalid responses). Both representations correct on 2/12 vs 1/12 masks; consistency 7/12 vs 9/12. Greater consistency is not greater accuracy. Candidate fails to demonstrate improved retention. No promotion or change to active curriculum.
- Local elapsed batches (seconds), parent: 1.73447, 1.06693, 1.07623, 1.07387, 1.10470, 1.07797; candidate: 1.06390, 1.07090, 0.88557, 1.08605, 1.07858, 1.08115. First run includes warmup; alternating order, no end-to-end/TTFT or robust latency claim.
- Four isolated unit tests pass normally and with Python -O; 19 previous tests pass. Reference is a separate C++ executable.

## Reproduce the synthetic controls

Use the modules in this folder and the preceding v42 exposure/fresh-panel labs on PYTHONPATH. Run `python -m unittest discover -s .` here. `c++ -std=c++20 -O2 popcount_ref.cpp -o popcount_ref` builds the independent reference, reading pairs of unsigned decimal integers from stdin. The public default example seed is for synthetic checks, not the private evaluation.

The number of cases is small and paired; report results per mask as well as per response. Other curricula, pretraining exposure and semantic generalisation outside this family were not established. Keep actual holdouts out of training.
