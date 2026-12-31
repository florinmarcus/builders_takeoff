import sys,json,subprocess; sys.path[:0]=['.']
from pathlib import Path
from tests.test_outside_openings import drawn_pdf
K=.05; T=Path(sys.argv[1]); T.mkdir(); trees=sys.argv[2:]
faces=[((2,y),(12,y)) for y in (-5,-5.3)]
lines=[*faces,*(((x,-5),(x,-5.3)) for x in (3,3.6,3.75,4.9,7,8.2,9.5,10.5,11,11.6))]
words=[("Q-01",(3.1,-4.6)),("Q-02",(4.1,-4.6)),("Q-03",(7.4,-4.6)),("Q-04",(9.8,-4.6)),("Q-05",(11.1,-4.6)),("Q-08",(6,-9))]
pa=lambda p:(p[0]/K,-p[1]/K)
plan=drawn_pdf(T/"plan.pdf",[tuple(map(pa,l)) for l in lines],[(t,pa(p)) for t,p in words])
def sched(name,rows):
    c=[(x,(22+30*i,25+6*r)) for r,row in enumerate(rows) for i,x in enumerate(row)]; n,m=len(rows),len(rows[0])
    return drawn_pdf(T/name,[((20,21+6*r),(20+30*m,21+6*r)) for r in range(n+1)]+[((20+30*i,21),(20+30*i,21+6*n)) for i in range(m+1)],c)
a=sched("a.pdf",[["Ref","S.O. size","Structural opening"],["Q-01","600 x 1200","600 x 1200"],["Q-02","1150 x 1200","1500 x 1200"],["Q-03","1200 x 2130 TBC",""],["Q-04","1000 x 1200 nib",""],["Q-05","600 x 1200",""],["Q-08","900 x 900","700 x 900"]])
b=sched("b.pdf",[["Ref","Frame size"],["Q-01","580 x 1180"],["Q-04","980 x 1180"],["Q-05","600 x 1200 nib"]])
put=lambda n,w:((T/n).parent.mkdir(exist_ok=True),(T/n).write_text(json.dumps(w)),str(T/n))[2]
cfg=put("config.json",{"plan":plan,"plan_number":"x","storey":"ground","plan_box_mm":[20,60,280,250]})
put("run/found.json",{"scale":50}); put("run/answers.json",{"walls":{"W1":{"face_a":faces[0],"face_b":faces[1],"external":True,"status":None}}})
for sheets in ([a],[a,b],[b],[]):
    r=[]
    for n,t in enumerate(trees):
        o=f"out{n}{len(sheets)}{sheets[:1]==[b]}"
        kinds=["wall","window","window","wall","outside door","wall","window","wall","window","wall"]
        put(f"{o}/openings_said.json",{"K":{f"K{i}":{"what":w} for i,w in enumerate(kinds,1)},"T":{f"T{i}":{"what":"window or outside door"} for i in range(1,7)}})
        d=subprocess.run([sys.executable,f"{t}/proto/w1232/openings.py",cfg,str(T/"run"),put("s.json",{"schedules":sheets}),str(T/o),"--saved"],capture_output=True,text=True,cwd=t); assert d.returncode==0,d.stderr
        r.append((T/o/"openings.json").read_text())
    print("windows step,",len(sheets),"sheets:","SAME" if r[0]==r[1] else "DIFFERENT", len(r[0]),"characters")
