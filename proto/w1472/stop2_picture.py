import sys, json, shutil
from pathlib import Path
sys.path[:0]=[sys.argv[1]]
import tests.run_house as rh
home=Path(sys.argv[2]); shutil.rmtree(home, ignore_errors=True); home.mkdir(parents=True)
rh.ROOMS["First floor"]=("Zephyr","Office")
job=rh.Job(home,("Ground floor","First floor"),**{"First floor":{"stair":True}})
f=job.ai/"said.json"; f.write_text(json.dumps({**json.loads(f.read_text()),"stairs":{"First floor":["RG1"]}}))
job.sheets(); job.go(); print(job.open(2)["First floor"]/"picture.png"); print(json.loads((job.open(2)["First floor"]/"question.json").read_text())["text"])
