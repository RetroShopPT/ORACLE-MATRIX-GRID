"""Operand projection for recognized v42 numeric question forms."""
import re
def normalized(q):return q.split(": ",1)[-1] if re.match(r"^(M68K|ARM64|C|CPP|VERILOG|PYTHON|SWIFT|LOGIC): ",q) else q
# Project actual input operands (not answer), ignoring operand bits unused by an operation.
def key(q):
 q=normalized(q)
 patterns=[
 (1,r"Store (\d+) as big endian uint32\. Read bytes 2,3 as little endian uint16 \(zero based\)\.",lambda x:(x&65535,)),
 (2,r"Add low 16 bits of (\d+) and (\d+) with carry-in 1\. Return carry-out\.",lambda x,b:(x&65535,b)),
 (3,r"Rotate low 16 bits of (\d+) left (\d+) within 16 bits\.",lambda x,n:(x&65535,n)),
 (4,r"Replace bits (\d+)\.\.(\d+) of (\d+) with low nibble of (\d+) \(LSB=0\)\.",lambda hi,n,x,b:(x,n,b&15)),
 (5,r"PC after fetch=(\d+)\. Add signed 8-bit displacement encoded by low byte of (\d+)\. Wrap to 24 bits\.",lambda x,b:(x&0xffffff,b&255)),
 (6,r"NEO68K clock: (\d+) internal cycles at x(\d+), (\d+) fixed bus ticks\. Each base cycle or tick costs 4 units\. Scale internal only\. Total units\?",lambda x,s,b:(x,s,b)),
 (7,r"For r=(\d+), repeat (\d+) times: r=\(\(r>>1\) XOR (\d+)\) AND 65535\. Final r\?",lambda x,n,b:(x&131071,n,b)),
 (8,r"Fix uint32 alignment bug: \((\d+)\+(\d+)\) & (\d+) should round \d+ UP to multiple of (\d+)\. Return corrected result\.",lambda x,a,m,cap:(x,cap)),
 (9,r"Ring capacity (\d+), one empty slot\. Read index=(\d+) modulo capacity, write index=(\d+) modulo capacity\. Free slots\?",lambda cap,x,b:(cap,x%cap,b%cap)),
 (10,r"D0=(\d+), D1=(\d+)\. MOVE\.B D1,D0\. Unsigned D0\?",lambda x,b:(x&0xffffff00,b&255))]
 for f,p,fn in patterns:
  m=re.fullmatch(p,q)
  if m:return (f,*fn(*map(int,m.groups())))
 return None
