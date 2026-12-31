import sys,time,random,cProfile,pstats
sys.path[:0]=['.','proto/w1232']
import pymupdf
from pathlib import Path
from bim.reader.job.schedule_sheets import find
import schedules
out=Path('/tmp/w1446_big'); out.mkdir(exist_ok=True)
random.seed(1)
for n in (500,2000,6000):
    d=pymupdf.open()
    for _ in range(3):
        p=d.new_page(width=2384,height=1684)
        s=p.new_shape()
        for i in range(n):
            x,y=random.random()*2300,random.random()*1600; L=5+random.random()*60
            s.draw_line((x,y),(x+L,y) if i%2 else (x,y+L))
        s.finish(width=.3); s.commit()
        for i in range(400): p.insert_text((random.random()*2300,random.random()*1600),f"{random.randint(100,9000)}",fontsize=7)
    f=out/f'{n}.pdf'; d.save(f)
    t=time.time(); pages=schedules.pages_of(str(f)); a=time.time()-t
    t=time.time(); pr=cProfile.Profile(); pr.enable(); find(pages,{'Q01'}); pr.disable(); b=time.time()-t
    print(n,'lines: open',round(a/3,2),'s a page; find',round(b/3,2),'s a page (profiled)')
pstats.Stats(pr).sort_stats('cumtime').print_stats(14)
