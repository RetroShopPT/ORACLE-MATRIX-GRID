import Metal
let device=MTLCreateSystemDefaultDevice()!
let library=try device.makeLibrary(source:"""
#include <metal_stdlib>
using namespace metal;
kernel void sat(device uint2* out [[buffer(0)]], uint i [[thread_position_in_grid]]) {
 uint n=(i>>8)+(i&255u);out[i]=uint2(min(255u,n),n&255u);
}
""", options:nil)
let pipeline=try device.makeComputePipelineState(function:library.makeFunction(name:"sat")!)
let buffer=device.makeBuffer(length:65536*8,options:.storageModeShared)!
let cmd=device.makeCommandQueue()!.makeCommandBuffer()!
let enc=cmd.makeComputeCommandEncoder()!
enc.setComputePipelineState(pipeline);enc.setBuffer(buffer,offset:0,index:0)
enc.dispatchThreads(MTLSize(width:65536,height:1,depth:1),threadsPerThreadgroup:MTLSize(width:min(256,pipeline.maxTotalThreadsPerThreadgroup),height:1,depth:1))
enc.endEncoding();cmd.commit();cmd.waitUntilCompleted()
precondition(cmd.status == .completed)
let out=buffer.contents().bindMemory(to:SIMD2<UInt32>.self,capacity:65536)
for i in 0..<65536 { let n=UInt32(i/256+i%256);precondition(out[i]==SIMD2(min(255,n),n%256)) }
print("Metal PASS 65536")
