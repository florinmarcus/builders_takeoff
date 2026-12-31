import sys,random,time,json
sys.path[:0]=[sys.argv[1]]
from bim.reader.job import door_schedule as ds
from bim.reader.job.schedule_sheets import find,Page
from tests.test_outside_openings import table
random.seed(7); out=[]
t=time.time()
for k in range(400):
    rules=[]
    for _ in range(random.choice((20,200,900))):
        x,y,L=(random.randint(0,120 if k%2 else 800) for _ in range(3)); j=random.random()*.6
        rules.append(((x,y+j),(x+L%90+2,y+j)) if random.random()<.5 else ((x+j,y),(x+j,y+L%90+2)))
    for r in range(2): rules+=table([["a"]*random.randint(2,5)]*random.randint(1,6),x0=random.randint(0,99))[1]
    out.append(repr(ds._tables(rules)))
import hashlib; print(hashlib.sha256("".join(out).encode()).hexdigest(), sum(len(x)>4 for x in out), round(time.time()-t,1),'s')
