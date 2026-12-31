import sys,json,os; sys.path[:0]=[os.getcwd()]
from pathlib import Path
from tests import run_house as h
kind,out=sys.argv[1],Path(sys.argv[2])
def awkward(path,tags=()):
    import pymupdf
    page=(pdf:=pymupdf.open()).new_page(); page.insert_text((60,70),"Door Schedule",fontsize=9)
    rows=(("Ref","Leaf Size","Door Leaf Size"),("D1","826 x 2040","800 x 2040"),("D2","826 x 2040 TBC",""),("D2","790 x 2040",""))
    for n,row in enumerate(rows):
        for x,t in zip((60,160,260),row): page.insert_text((x,95+20*n),t,fontsize=8)
    low=80+20*len(rows)
    for a,b in (*(((50,80+20*n),(350,80+20*n)) for n in range(len(rows)+1)),*(((x,80),(x,low)) for x in (50,150,250,350))): page.draw_line(a,b)
    pdf.save(path)
if kind=="awkward": h.schedule=awkward
out.mkdir(parents=True)
job=h.Job(out,("Ground floor","First floor")); job.go(); job.sheets(); job.go(); job.yes()
asked=job.doubts(lambda q:"flat" if q["question"]=="ceiling" else "unknown")
d=job.draft()
lst,=job.run.rglob("list.json")
doors=[json.loads(p.read_text()) for p in sorted(job.run.rglob("doors.json"))]
t=json.dumps({"draft":d,"list":json.loads(lst.read_text()),"doors":doors,"asked":[q["text"] for q in asked]},indent=1,sort_keys=True).replace(str(out),"OUT")
(out/"result.json").write_text(t)
