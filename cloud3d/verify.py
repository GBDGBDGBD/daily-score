from pathlib import Path
import json, sys
from PIL import Image
root=Path(sys.argv[1])
sheet=Image.new('RGB',(448*3,448*2),'#132528')
stats=[]
for i,name in enumerate(['gem','vase','orrery']):
    d=root/name
    report=json.loads((d/'check.json').read_text())
    comparison=json.loads((d/'metrics.json').read_text())
    assert set(report['formats'])=={'blend','obj','stl','glb'}
    assert report['history'][-1]['margin']>10
    assert (d/'model.mtl').is_file()
    stats.append([name,report['triangles'],comparison['raw']['silhouette_iou']])
    for j,view in enumerate(['hero','rear']):
        im=Image.open(d/(view+'.png')).convert('RGBA')
        sheet.paste(im,(448*i,448*j),im)
assert stats[0][1]<stats[1][1]<stats[2][1]
sheet.save(root/'contact.jpg',quality=94)
(root/'summary.json').write_text(json.dumps(stats,indent=2))
print(stats)
