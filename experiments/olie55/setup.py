from prepare import *
w.out=base
w.guard()
m=root/'olie54/vendor/Moira/Moira'
run(cc.with_name('clang++.exe'),'-std=c++20','-O0','-I',m,'mo.cpp',*sorted(m.rglob('*.cpp')),'-o','mo.exe')
run(sys.executable,'-B','cycle.py')
