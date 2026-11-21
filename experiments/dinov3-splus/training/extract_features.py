import csv,hashlib,json,sys,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
import pillow_heif
import torch

EXP=Path(__file__).resolve().parents[1]
SRC=Path(__file__).resolve().parent/'vendor'/'dinov3-main'
sys.path.insert(0,str(SRC))
from dinov3.hub.backbones import dinov3_vits16plus
p=Path(r'C:\CAPSTONE.2\dinov3_vits16plus_pretrain_lvd1689m-4057cbaa.pth')
manifest=EXP/'data'/'dataset_manifest.csv'
feature_dir=EXP/'training'/'features'; feature_dir.mkdir(parents=True,exist_ok=True)
out=feature_dir/'dinov3_vits16plus_cls_336_features.npz'
torch.set_num_threads(4)
pillow_heif.register_heif_opener()
mean=np.array([0.485,0.456,0.406],dtype=np.float32)
std=np.array([0.229,0.224,0.225],dtype=np.float32)

def preprocess(path):
    with Image.open(path) as im:
        im.load(); image=ImageOps.exif_transpose(im).convert('RGB')
    short=384; w,h=image.size; scale=short/min(w,h)
    size=(max(short,round(w*scale)),max(short,round(h*scale)))
    resized=image.resize(size,Image.Resampling.BICUBIC)
    left=(resized.width-336)//2; top=(resized.height-336)//2
    crop=resized.crop((left,top,left+336,top+336))
    arr=np.asarray(crop,dtype=np.float32)/255.0
    arr=((arr-mean)/std).transpose(2,0,1).copy()
    return torch.from_numpy(arr).unsqueeze(0)

rows=list(csv.DictReader(manifest.open(encoding='utf-8-sig',newline='')))
if out.exists(): raise SystemExit(f"Refusing to overwrite existing feature cache: {out}")
sd=torch.load(p,map_location='cpu',weights_only=True)
model=dinov3_vits16plus(pretrained=False)
model.load_state_dict(sd,strict=True); model.eval()
entries=[]; vectors=[]; bad=[]
start=time.perf_counter()
for i,row in enumerate(rows,1):
    try:
        x=preprocess(EXP/'data'/row['image_path'])
        with torch.inference_mode():
            feat=model.forward_features(x)['x_norm_clstoken'][0].cpu().numpy().astype(np.float32)
        if feat.shape!=(384,) or not np.isfinite(feat).all(): raise ValueError(f'bad CLS feature {feat.shape}')
        entries.append(row['zip_entry']); vectors.append(feat)
    except Exception as exc:
        bad.append({'zip_entry':row['zip_entry'],'error':repr(exc)})
    if i%10==0 or i==len(rows):
        print(f'processed={i}/{len(rows)} features={len(vectors)} elapsed_s={time.perf_counter()-start:.1f}',flush=True)
        if bad: print('decode_errors',json.dumps(bad[-3:]),flush=True)
        tmp=out.with_suffix('.tmp')
        with tmp.open('wb') as f:
            np.savez_compressed(f,entries=np.array(entries,dtype=str),features=np.stack(vectors),dataset_manifest=str(manifest))
        tmp.replace(out)
if bad: raise SystemExit(f'{len(bad)} image(s) failed; see the printed errors; cache contains only successfully extracted rows')
meta={'architecture':'dinov3_vits16plus','checkpointSha256':hashlib.sha256(p.read_bytes()).hexdigest(),'officialImplementationCommit':'6876159a11b4df116f30f667f8c9888617df0751','feature':'forward_features()["x_norm_clstoken"]','featureDimension':384,'inputShape':[1,3,336,336],'preprocessing':'EXIF transpose; resize short side 384 with Pillow bicubic; center crop 336; RGB [0,1]; ImageNet mean/std from official dinov3/data/transforms.py; NCHW float32','batchSize':1,'device':'cpu','torch':torch.__version__,'images':len(entries),'seconds':time.perf_counter()-start,'cacheSha256':hashlib.sha256(out.read_bytes()).hexdigest()}
(EXP/'reports'/'feature_extraction.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
print(json.dumps(meta,indent=2))
