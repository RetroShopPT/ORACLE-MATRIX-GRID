import Foundation
import CoreML
import CreateML
import TabularData
import Metal
import NaturalLanguage

func emit(_ object: [String: Any]) throws {
    let data = try JSONSerialization.data(withJSONObject: object, options: [.sortedKeys])
    print(String(decoding: data, as: UTF8.self))
}
func ms(_ start: UInt64) -> Double { Double(DispatchTime.now().uptimeNanoseconds - start) / 1_000_000 }
func probe() throws {
    let gpu = MTLCreateSystemDefaultDevice()
    let config = MLModelConfiguration()
    config.computeUnits = .cpuAndNeuralEngine
    let embedding = NLEmbedding.sentenceEmbedding(for: .english)
    try emit(["metal_device": gpu?.name ?? "unavailable",
              "unified_memory": gpu?.hasUnifiedMemory ?? false,
              "coreml_configuration": "cpuAndNeuralEngine",
              "ane_execution_verified": false,
              "english_sentence_embedding": embedding != nil,
              "embedding_dimension": embedding?.dimension ?? 0])
}
func embed() throws {
    let data = FileHandle.standardInput.readDataToEndOfFile()
    guard data.count <= 32768,
          let req = try JSONSerialization.jsonObject(with: data) as? [String: Any],
          let texts = req["texts"] as? [String], texts.count <= 16,
          texts.allSatisfy({ $0.count <= 512 })
    else { throw NSError(domain: "OLIE", code: 1, userInfo: [NSLocalizedDescriptionKey:"Invalid bounded embedding request"]) }
    let lang = (req["language"] as? String) == "pt" ? NLLanguage.portuguese : NLLanguage.english
    guard let model = NLEmbedding.sentenceEmbedding(for: lang) else {
        try emit(["available":false,"vectors":[]]); return
    }
    let vectors: [Any] = texts.map { t in
        if let v = model.vector(for: t), v.allSatisfy({ $0.isFinite }) { return v as Any }
        return NSNull()
    }
    try emit(["available":true,"dimension":model.dimension,"revision":model.revision,"vectors":vectors])
}
func coreMLBenchmark(_ root: URL) throws -> [String: Any] {
    var table = DataFrame()
    let xs = (0..<64).map(Double.init)
    table.append(column: Column(name: "x", contents: xs))
    table.append(column: Column(name: "y", contents: xs.map { 2*$0+1 }))
    let training = DispatchTime.now().uptimeNanoseconds
    let reg = try MLLinearRegressor(trainingData: table, targetColumn: "y")
    let trainMS = ms(training)
    let url = root.appendingPathComponent("synthetic.mlmodel")
    try reg.write(to: url)
    let compiled = try MLModel.compileModel(at: url)
    defer { try? FileManager.default.removeItem(at: compiled) }
    var results = [[String: Any]]()
    for (name,unit) in [("cpuOnly",MLComputeUnits.cpuOnly),("all",MLComputeUnits.all),("cpuAndNeuralEngine",MLComputeUnits.cpuAndNeuralEngine),("cpuAndGPU",MLComputeUnits.cpuAndGPU)] {
        do {
            let config = MLModelConfiguration(); config.computeUnits = unit
            let model = try MLModel(contentsOf: compiled, configuration: config)
            let input = try MLDictionaryFeatureProvider(dictionary: ["x": 17.0])
            _ = try model.prediction(from: input)
            let start = DispatchTime.now().uptimeNanoseconds
            var value = 0.0
            let n = 20
            for _ in 0..<n {
                guard let f = try model.prediction(from: input).featureValue(for: "y") else {
                    throw NSError(domain: "OLIE", code: 2)
                }
                value = f.doubleValue
            }
            results.append(["configuration":name,"mean_ms":ms(start)/Double(n),"prediction":value,"absolute_error":abs(value-35),"passed":value.isFinite && abs(value-35)<2])
        } catch { results.append(["configuration":name,"error_type":String(describing:type(of:error)),"passed":false]) }
    }
    return ["training_ms":trainMS,"synthetic_expected":35,"predictions":results,"ane_execution_verified":false,"note":"Compute-unit configuration is permission, not proof which physical engine performed inference."]
}
func metalBenchmark() throws -> [String:Any] {
    guard let dev = MTLCreateSystemDefaultDevice(), let queue = dev.makeCommandQueue() else { return ["available":false] }
    let shader = """
    #include <metal_stdlib>
    using namespace metal;
    kernel void add_vectors(device const float *a [[buffer(0)]], device const float *b [[buffer(1)]], device float *c [[buffer(2)]], uint id [[thread_position_in_grid]]) { c[id] = a[id] + b[id]; }
    """
    let lib = try dev.makeLibrary(source:shader,options:nil)
    guard let function = lib.makeFunction(name:"add_vectors") else { return ["available":false] }
    let pipeline = try dev.makeComputePipelineState(function:function)
    let count = 65536
    let a=(0..<count).map { Float($0 % 1000) }; let b=(0..<count).map { Float($0 % 17) }
    var cpu=[Float](repeating:0,count:count)
    let start = DispatchTime.now().uptimeNanoseconds
    for i in 0..<count { cpu[i]=a[i]+b[i] }
    let cpuMS=ms(start)
    let bytes=count*MemoryLayout<Float>.stride
    guard let ba=dev.makeBuffer(bytes:a,length:bytes,options:.storageModeShared),
          let bb=dev.makeBuffer(bytes:b,length:bytes,options:.storageModeShared),
          let bc=dev.makeBuffer(length:bytes,options:.storageModeShared)
    else { return ["available":false] }
    func dispatch() throws -> Double {
        guard let command=queue.makeCommandBuffer(),let encoder=command.makeComputeCommandEncoder() else { throw NSError(domain:"OLIE",code:3) }
        encoder.setComputePipelineState(pipeline)
        encoder.setBuffer(ba,offset:0,index:0); encoder.setBuffer(bb,offset:0,index:1); encoder.setBuffer(bc,offset:0,index:2)
        encoder.dispatchThreads(MTLSize(width:count,height:1,depth:1),threadsPerThreadgroup:MTLSize(width:min(256,pipeline.maxTotalThreadsPerThreadgroup),height:1,depth:1))
        encoder.endEncoding()
        let t=DispatchTime.now().uptimeNanoseconds; command.commit(); command.waitUntilCompleted()
        guard command.status == .completed else { throw NSError(domain:"OLIE",code:4) }
        return ms(t)
    }
    _=try dispatch()
    let timings=try (0..<5).map { _ in try dispatch() }
    let result=bc.contents().bindMemory(to:Float.self,capacity:count)
    var error:Float=0
    for i in 0..<count {error=max(error,abs(result[i]-cpu[i]))}
    return ["available":true,"gpu":dev.name,"elements":count,"cpu_single_pass_ms":cpuMS,"gpu_warmed_mean_wall_ms":timings.reduce(0,+)/Double(timings.count),"gpu_trials":timings.count,"max_absolute_error":Double(error),"passed":error==0,"note":"Tiny vector addition; GPU wall time includes submission/wait; not a general speedup claim."]
}
do {
    switch CommandLine.arguments.dropFirst().first ?? "probe" {
    case "probe": try probe()
    case "embed": try embed()
    case "benchmark":
        guard CommandLine.arguments.count==3 else { throw NSError(domain:"OLIE",code:5) }
        let root=URL(fileURLWithPath:CommandLine.arguments[2],isDirectory:true)
        var r=[String:Any]()
        do { r["coreml"]=try coreMLBenchmark(root) } catch {r["coreml"]=["error":String(describing:type(of:error))]}
        do { r["metal"]=try metalBenchmark() } catch {r["metal"]=["error":String(describing:type(of:error))]}
        try emit(r)
    default: throw NSError(domain:"OLIE",code:6)
    }
} catch { FileHandle.standardError.write(Data("OLIE native failure: \(error.localizedDescription)\n".utf8)); exit(1) }
