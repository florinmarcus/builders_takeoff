import sys, json, shutil
from pathlib import Path
root,home=Path(sys.argv[1]),Path(sys.argv[2]); sys.path[:0]=[str(root)]
import tests.run_house as rh, openpyxl
assert str(root) in rh.__file__
shutil.rmtree(home, ignore_errors=True); home.mkdir(parents=True)
rh.ROOMS["First floor"]=("Bedroom","Zephyr")
job=rh.Job(home,("Ground floor","First floor"),**{"Ground floor":{"stair":True}})
f=job.ai/"said.json"; f.write_text(json.dumps({**json.loads(f.read_text()),"stairs":{"First floor":["RG2"]}}))
job.sheets(); job.go(); job.yes(); job.go("--no-answer")
path,=(job.run/"draft").glob("*.xlsx")
b=openpyxl.load_workbook(path)
Path(sys.argv[3]).write_text("".join(f"{ws.title}: {c.value}\n" for ws in b for r in ws.iter_rows() for c in r if c.value is not None).replace(str(home),"HOME"))
