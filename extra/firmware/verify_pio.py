"""Audit actual PIO machine words produced by pioasm, including empty control FIFO."""
import re,sys
from pathlib import Path
source=Path(sys.argv[1]).read_text()
def code(name):
    t=source.split(name+'_program_instructions[] = {')[1].split('};')[0]
    return [int(v,16) for v in re.findall(r'0x[0-9a-f]{4}',t)]
adc=code('converter')
# RP2040 3.5.6.1 includes both pin mapping stages and both synchroniser stages.
# ADC08100 tOD is 8.5 ns maximum under the data sheet's test conditions.
assert adc==[0xb242,0xa242,0xb142,0x5008,0x0242,0x0005], [hex(i)for i in adc]
assert re.search(r'pio_sm_put\(BUS,SM_ADC,4u\*plan.rx_words-1u\)',Path(__file__).with_name('main.c').read_text())
for n in (1,4,32,8192,136400):
    x=n-1
    pc=t=sample=0
    while pc!=5:
        w=adc[pc]
        assert t<6*n+6
        for i in range(1+((w>>8)&15)):
            assert (w>>12)&1 == ((t+i)%6<3)
        if w==0x5008:
            assert t==8+sample*6
            # Sweep a deliberately slow total external delay, including the
            # clock/digital I/O buffers, converter, traces and input setup.
            for delay_ns in (4.4,8.5,12,16,20,24,28):
                last=int(((t-4)*1000/132-delay_ns)//(6000/132))
                assert last==sample
            sample+=1
        if w==0x0242:
            pc=(w&31) if x else pc+1
            x-=1
        else:pc=(pc+1)%len(adc)
        t+=1+((w>>8)&15)
    assert sample==n and t==6*n+6
print("ADC reads at tick 8. Four-tick external budget is 30.30 ns before guard bands.")
assert code('carrier')==[0x6001]
p=code('gates')
assert p[0]==0x8080 and p[1:]==[0x6a03]*9+[0x6903]
times=[];states=[];t=0
for word in (0x3fffffff,None,None):
    for w in p:
        if w==0x8080:osr=word or 0
        else:
            times.append(t)
            states.append(osr&7)
            osr>>=3
        t+=(1+((w>>8)&31))*12
assert times==[12+132*k for k in range(30)]
assert states==10*[7]+[0]*20
print("22 MS/s converter, 132 MHz carrier, 1 us enables. Control FIFO starvation clears all outputs within one 10 us word.")
