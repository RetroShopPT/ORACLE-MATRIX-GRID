"""Measure a fixed healthy synthetic stream, not inference or network latency."""
import json
import statistics
import time
import model_probe as probe


def measure(n=300):
    # 96 content frames, thinking kept separately; same bytes in both builds.
    frames=[b'{"message":{"content":"","thinking":"synthetic"},"done":false}']
    frames += [b'{"message":{"content":"1"},"done":false}']*96
    frames += [b'{"done":true,"done_reason":"stop","eval_count":96,"eval_duration":96000000}']
    for _ in range(10):
        probe.parse_stream(frames,"ollama",lambda:1)
    times=[]
    for _ in range(n):
        start=time.perf_counter_ns()
        result=probe.parse_stream(frames,"ollama",lambda:1)
        times.append((time.perf_counter_ns()-start)/1000)
        assert result==dict(answer="1"*96, first_content=1, finish="stop",
                            terminal=True,completed=True,tokens=96,tokens_per_second=1000)
    return dict(samples=n,frames=len(frames),p50_us=round(statistics.median(times),3),
                p95_us=round(sorted(times)[int(.95*n)-1],3))

if __name__=="__main__":
    print(json.dumps(measure()))
