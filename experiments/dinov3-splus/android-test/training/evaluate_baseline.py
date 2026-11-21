import csv, json
from pathlib import Path
import numpy as np
from sklearn.metrics import accuracy_score, balanced_accuracy_score, classification_report, confusion_matrix, f1_score

root=Path(__file__).resolve().parents[1]
head=json.loads((root/'data'/'baseline_v15_classifier_head.json').read_text(encoding='utf-8'))
cache=np.load(root/'data'/'legacy_holdout_dinov2_features.npz',allow_pickle=False)
features={str(k):v for k,v in zip(cache['entries'],cache['features'])}
with (root/'data'/'legacy_holdout_manifest.csv').open(encoding='utf-8-sig',newline='') as f:
    rows=list(csv.DictReader(f))
test=[r for r in rows if r['split']=='test']
labels=[str(c['name']) for c in head['classes']]
assert len(test)==47 and all(r['zip_entry'] in features for r in test)
X=np.stack([features[r['zip_entry']] for r in test]).astype(np.float64)
X/=np.maximum(np.linalg.norm(X,axis=1,keepdims=True),1e-12)
X=(X-np.array(head['mean']))/np.array(head['scale'])
logits=X@np.array(head['weights']).T+np.array(head['bias'])
logits-=logits.max(axis=1,keepdims=True)
p=np.exp(logits); p/=p.sum(axis=1,keepdims=True)
pred=np.array(labels)[p.argmax(axis=1)]
y=np.array([r['canonical_label'] for r in test])
rep=classification_report(y,pred,labels=labels,output_dict=True,zero_division=0)
cm=confusion_matrix(y,pred,labels=labels)
result={'model_version':head['modelVersion'],'architecture':'DINOv2 ViT-S/14 frozen CLS + v15 logistic-regression head','embedding_model':head['embeddingModel'],'test_count':len(test),'class_order':labels,'accuracy':float(accuracy_score(y,pred)),'balanced_accuracy':float(balanced_accuracy_score(y,pred)),'macro_f1':float(f1_score(y,pred,labels=labels,average='macro')),'per_class':{c:{m:rep[c][m] for m in ('precision','recall','f1-score','support')} for c in labels},'confusion_matrix':cm.tolist(),'rows_expected_columns_predicted':True,'spotting_to_powdery':int(((y=='Spotting')&(pred=='Powdery Mildew')).sum()),'powdery_to_spotting':int(((y=='Powdery Mildew')&(pred=='Spotting')).sum()),'by_source_part':{}}
for part in sorted({r['source_part'] for r in test}):
    ix=np.array([i for i,r in enumerate(test) if r['source_part']==part])
    result['by_source_part'][part]={'n':len(ix),'accuracy':float(accuracy_score(y[ix],pred[ix])),'balanced_accuracy':float(balanced_accuracy_score(y[ix],pred[ix])),'macro_f1':float(f1_score(y[ix],pred[ix],labels=labels,average='macro',zero_division=0)),'confusion_matrix':confusion_matrix(y[ix],pred[ix],labels=labels).tolist()}
(root/'reports'/'baseline_v15_metrics.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
