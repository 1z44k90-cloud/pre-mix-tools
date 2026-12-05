"""Run from repository root; compile the shared P3 harness with/without PITCH_R1_TEST."""
import array
import json
import math
import statistics
import subprocess
import sys

old, new = sys.argv[1:3]
failures = []
for rate in (44100, 48000):
    def render(exe, samples, block=64, amount=1, events="none"):
        proc = subprocess.run([exe,str(rate),str(block),str(amount),"512",events],
                              input=array.array("d",samples).tobytes(), capture_output=True, check=True)
        y = array.array("d")
        y.frombytes(proc.stdout)
        count, allocations, p99, peak = proc.stderr.split()
        assert int(allocations) == 0
        return y, float(p99)*rate/(64*1e4)

    signal = [.35*math.sin(2*math.pi*392*i/rate) for i in range(2*rate)]
    y, cpu = render(new,signal)
    crossings = [i-y[i]/(y[i+1]-y[i]) for i in range(rate,2*rate-1) if y[i]<=0<y[i+1]]
    hz = rate*(len(crossings)-1)/(crossings[-1]-crossings[0])
    variable,_ = render(new,signal,0)
    dry,_ = render(new,signal,amount=0)
    prefix,_ = render(new,signal[:rate]+[0.]*rate)
    switched,_ = render(new,signal,events="events")
    delayed = array.array("d",[0.]*1602+signal[:-1602])
    def edge(name, x, mode, index):
        report = {}
        for label,exe in (("p3",old),("r1",new)):
            a,_ = render(exe,x,events=mode)
            section = a[index:index+rate//12]
            report[label] = max(abs(a[i]-a[i-1]) for i in range(index,index+len(section)))
            w = rate//200
            report[label+"_min_rms"] = min(math.sqrt(statistics.mean(v*v for v in section[i:i+w]))
                                            for i in range(0,len(section)-w+1,w))
        if report["r1"] > report["p3"] + .04: failures.append(name)
        return report
    loss = signal[:rate]+[0.]*rate
    span = signal[:rate]+[.35*math.sin(2*math.pi*196*i/rate) for i in range(rate)]
    rows = {name:edge(name,s,mode,i) for name,s,mode,i in [
        ("bypass_on",signal,"events",rate//2),("bypass_off",signal,"events",rate),
        ("loss",loss,"none",rate),("span",span,"none",rate)]}
    impulse,_ = render(new,[1.]+[0.]*2000,amount=0)
    checks = {"pitch":abs(1200*math.log2(hz/440))<=5,"dry":dry==delayed,
              "impulse":impulse.count(0.)==2000 and impulse[1602]==1.,
              "bypass":switched[rate//2+rate//100:rate]==delayed[rate//2+rate//100:rate],
              "partition":variable==y,"causal_prefix":prefix[:rate]==y[:rate],
              "cpu":cpu<25}
    failures.extend(k for k,v in checks.items() if not v)
    print(json.dumps(dict(rate=rate,hz=hz,cpu_p99_percent=cpu,checks=checks,edges=rows)))
if failures:
    sys.exit("FAIL "+str(failures))
