from olie50 import lookup, train
import timeit

assert train(50)['verified'] == 147600
assert lookup('M68K ADD.B src=1 dst=127')['answer'] == 'ADD.B dst=0x80 | X=0 N=1 Z=0 V=1 C=0'
assert lookup('M68K SUB.W src=1 dst=0')['answer'] == 'SUB.W dst=0xFFFF | X=1 N=1 Z=0 V=0 C=1'
assert lookup('M68K ADD.L src=1 dst=0xffffffff')['answer'] == 'ADD.L dst=0x00000000 | X=1 N=0 Z=1 V=0 C=1'
assert lookup('M68K ADD.B src=256 dst=0') is None
assert lookup('hello') is None
print('mean ms', timeit.timeit(lambda: lookup('M68K ADD.B src=1 dst=127'), number=1000))
