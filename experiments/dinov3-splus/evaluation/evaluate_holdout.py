import csv,json
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from sklearn.metrics import accuracy_score,balanced_accuracy_score,classification_report,confusion_matrix,f1_score

EXP=Path(__file__).resolve().parents[1]
classes=['Healthy','Spotting','Powdery Mildew']
with (EXP/'data'/'dataset_manifest.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
test=[r for r in rows if r['split']=='test']
assert len(test)==47
z3=np.load(EXP/'training'/'features'/'dinov3_vits16plus_cls_336_features.npz',allow_pickle=False)
f3={str(k):v.astype(np.float64) for k,v in zip(z3['entries'],z3['features'])}
assert all(r['zip_entry'] in f3 for r in test)
head3=json.loads((EXP/'weights'/'dinov3_classifier_head.json').read_text(encoding='utf-8'))
X3=np.stack([f3[r['zip_entry']] for r in test]); X3/=np.maximum(np.linalg.norm(X3,axis=1,keepdims=True),1e-12)
X3=(X3-np.array(head3['mean']))/np.array(head3['scale'])
L3=X3@np.array(head3['weights']).T+np.array(head3['bias']); L3-=L3.max(axis=1,keepdims=True); P3=np.exp(L3); P3/=P3.sum(axis=1,keepdims=True)
pred3=np.array(classes)[P3.argmax(axis=1)]
# Baseline cache is a pre-existing frozen DINOv2 embedding cache; load the current v15 head.
z2=np.load(EXP/'data'/'legacy_holdout_dinov2_features.npz',allow_pickle=False)
f2={str(k):v.astype(np.float64) for k,v in zip(z2['entries'],z2['features'])}
assert all(r['zip_entry'] in f2 for r in test)
h2=json.loads((EXP/'data'/'baseline_v15_classifier_head.json').read_text(encoding='utf-8'))
X2=np.stack([f2[r['zip_entry']] for r in test]); X2/=np.maximum(np.linalg.norm(X2,axis=1,keepdims=True),1e-12)
X2=(X2-np.array(h2['mean']))/np.array(h2['scale'])
L2=X2@np.array(h2['weights']).T+np.array(h2['bias']); L2-=L2.max(axis=1,keepdims=True); P2=np.exp(L2); P2/=P2.sum(axis=1,keepdims=True)
base_classes=[c['name'] for c in h2['classes']]
assert base_classes==classes
pred2=np.array(classes)[P2.argmax(axis=1)]
y=np.array([r['canonical_label'] for r in test])

def metrics(pred):
    cr=classification_report(y,pred,labels=classes,output_dict=True,zero_division=0)
    return {'accuracy':float(accuracy_score(y,pred)),'balancedAccuracy':float(balanced_accuracy_score(y,pred)),'macroF1':float(f1_score(y,pred,labels=classes,average='macro',zero_division=0)),'perClass':{c:{k:cr[c][k] for k in ('precision','recall','f1-score','support')} for c in classes},'confusionMatrix':confusion_matrix(y,pred,labels=classes).tolist(),'rowsExpectedColumnsPredicted':True,'spottingToPowdery':int(((y=='Spotting')&(pred=='Powdery Mildew')).sum()),'powderyToSpotting':int(((y=='Powdery Mildew')&(pred=='Spotting')).sum())}
base=metrics(pred2); cand=metrics(pred3)
by_source={}
for source in sorted({r['source_part'] for r in test}):
    ix=np.array([i for i,r in enumerate(test) if r['source_part']==source])
    by_source[source]={'samples':len(ix),'classCounts':dict(Counter(y[ix])),'baselineAccuracy':float(accuracy_score(y[ix],pred2[ix])),'candidateAccuracy':float(accuracy_score(y[ix],pred3[ix])),'baselineConfusionMatrix':confusion_matrix(y[ix],pred2[ix],labels=classes).tolist(),'candidateConfusionMatrix':confusion_matrix(y[ix],pred3[ix],labels=classes).tolist()}
base_misses=np.where((y=='Spotting')&(pred2=='Powdery Mildew'))[0]
errors=[]
paired=Counter()
for i,r in enumerate(test):
    b=pred2[i]; c=pred3[i]; actual=y[i]
    paired[('correct' if b==actual else 'wrong')+'_'+('correct' if c==actual else 'wrong')]+=1
    errors.append({'zip_entry':r['zip_entry'],'group_id':r['group_id'],'source_part':r['source_part'],'actual':actual,'baselinePrediction':str(b),'baselineConfidence':float(P2[i].max()),'candidatePrediction':str(c),'candidateConfidence':float(P3[i].max()),'candidateProbabilities':{k:float(P3[i,j]) for j,k in enumerate(classes)}})
focus=[e for e in errors if e['actual']=='Spotting' and e['baselinePrediction']=='Powdery Mildew']
result={'testImages':len(test),'classCounts':dict(Counter(y)),'classOrder':classes,'baseline_v15':base,'dinov3_vits16plus':cand,'pairedCorrectness':dict(paired),'bySourcePart':by_source,'baselineSpottingToPowderyCases':focus,'candidateFixesAmongBaselineCases':sum(e['candidatePrediction']=='Spotting' for e in focus),'testUsedForModelSelection':False,'note':'Evaluation was run after C and the classifier configuration were frozen; source_part is a capture/source proxy, not a verified background label.'}
(EXP/'evaluation'/'holdout_comparison.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
with (EXP/'evaluation'/'holdout_predictions.csv').open('w',encoding='utf-8',newline='') as f:
    fields=['zip_entry','group_id','source_part','actual','baselinePrediction','baselineConfidence','candidatePrediction','candidateConfidence']+[f'candidateProb_{c}' for c in classes]
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
    for e in errors:w.writerow({**{k:e[k] for k in fields[:8]},**{f'candidateProb_{c}':e['candidateProbabilities'][c] for c in classes}})
print(json.dumps(result,indent=2))
