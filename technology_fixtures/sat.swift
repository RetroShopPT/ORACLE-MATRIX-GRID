for a in 0...255 { for b in 0...255 {
 let n=a+b
 precondition(UInt8(clamping:n)==(n>255 ? 255 : n))
 precondition(Int(UInt8(a) &+ UInt8(b)) == n % 256)
}}
print("Swift PASS 65536")
