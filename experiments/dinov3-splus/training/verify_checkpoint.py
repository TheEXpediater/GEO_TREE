import hashlib,json,sys,time
from pathlib import Path
import torch
EXP=Path(__file__).resolve().parents[1]
SRC=Path(__file__).resolve().parent/'vendor'/'dinov3-main'
sys.path.insert(0,str(SRC))
from dinov3.hub.backbones import dinov3_vits16plus
p=Path(r'C:\CAPSTONE.2\dinov3_vits16plus_pretrain_lvd1689m-4057cbaa.pth')
torch.set_num_threads(4)
raw=p.read_bytes(); sha=hashlib.sha256(raw).hexdigest()
sd=torch.load(p,map_location='cpu',weights_only=True)
model=dinov3_vits16plus(pretrained=False)
load=model.load_state_dict(sd,strict=True)
model.eval()
with torch.inference_mode():
 out=model.forward_features(torch.zeros(1,3,336,336))['x_norm_clstoken']
assert tuple(out.shape)==(1,384)
result={'path':str(p),'fileName':p.name,'sizeBytes':p.stat().st_size,'sha256':sha,'stateDictKeys':len(sd),'stateDictTensorNumel':sum(v.numel() for v in sd.values() if torch.is_tensor(v)),'modelParameterCount':sum(v.numel() for v in model.parameters()),'strictLoad':str(load),'architecture':'dinov3_vits16plus','embeddingDimension':384,'patchSize':16,'registerTokens':4,'inputShape':[1,3,336,336],'clsOutputShape':list(out.shape),'officialImplementationCommit':'6876159a11b4df116f30f667f8c9888617df0751','framework':torch.__version__}
(EXP/'reports'/'checkpoint_verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
