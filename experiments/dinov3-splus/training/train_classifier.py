import csv,json,math,time
from collections import Counter
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score,balanced_accuracy_score,classification_report,confusion_matrix,f1_score
from sklearn.model_selection import StratifiedGroupKFold

EXP=Path(__file__).resolve().parents[1]
manifest=EXP/'data'/'dataset_manifest.csv'
cache=np.load(EXP/'training'/'features'/'dinov3_vits16plus_cls_336_features.npz',allow_pickle=False)
feature={str(k):v.astype(np.float64) for k,v in zip(cache['entries'],cache['features'])}
with manifest.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
classes=['Healthy','Spotting','Powdery Mildew']; class_index={c:i for i,c in enumerate(classes)}
train=[r for r in rows if r['split']=='train']; val=[r for r in rows if r['split']=='validation']
assert len(train)==128 and len(val)==29
assert set(r['canonical_label'] for r in train)==set(classes)
assert not ({r['group_id'] for r in train}&{r['group_id'] for r in val})

def normalized_X(rs): return np.stack([feature[r['zip_entry']] for r in rs])
Xraw=normalized_X(train); y=np.array([class_index[r['canonical_label']] for r in train]); groups=np.array([r['group_id'] for r in train])
Xvraw=normalized_X(val); yv=np.array([r['canonical_label'] for r in val])
Xraw=Xraw/np.maximum(np.linalg.norm(Xraw,axis=1,keepdims=True),1e-12)
Xvraw=Xvraw/np.maximum(np.linalg.norm(Xvraw,axis=1,keepdims=True),1e-12)
mean=Xraw.mean(axis=0); scale=np.full(Xraw.shape[1],1/math.sqrt(Xraw.shape[1]))
X=(Xraw-mean)/scale; Xv=(Xvraw-mean)/scale
per_class_groups=[len(set(groups[y==i])) for i in range(len(classes))]
folds=min(5,min(per_class_groups)); assert folds>=2
cv=StratifiedGroupKFold(n_splits=folds,shuffle=True,random_state=42)
grid=[0.01,0.1,1.0,10.0]; scores={}
start=time.perf_counter()
for c in grid:
    fold=[]
    for it,iv in cv.split(X,y,groups):
        m=LogisticRegression(C=c,class_weight='balanced',max_iter=5000,random_state=42)
        m.fit(X[it],y[it]); pred=m.predict(X[iv])
        fold.append(float(f1_score(y[iv],pred,labels=list(range(3)),average='macro',zero_division=0)))
    scores[str(c)]=fold
best=max(grid,key=lambda c:(round(float(np.mean(scores[str(c)])),6),-c))
model=LogisticRegression(C=best,class_weight='balanced',max_iter=5000,random_state=42)
model.fit(X,y)
prob=model.predict_proba(Xv)
# sklearn sorts class indices; explicitly reorder to preserved application class order.
order=[list(model.classes_).index(i) for i in range(3)]
prob=prob[:,order]; pred=np.array(classes)[prob.argmax(axis=1)]
report=classification_report(yv,pred,labels=classes,output_dict=True,zero_division=0)
metrics={'samples':len(val),'accuracy':float(accuracy_score(yv,pred)),'balancedAccuracy':float(balanced_accuracy_score(yv,pred)),'macroF1':float(f1_score(yv,pred,labels=classes,average='macro',zero_division=0)),'perClass':{c:{k:report[c][k] for k in ('precision','recall','f1-score','support')} for c in classes},'confusionMatrix':confusion_matrix(yv,pred,labels=classes).tolist(),'rowsExpectedColumnsPredicted':True}
head={'formatVersion':1,'model':'dinov3_vits16plus','architecture':'DINOv3 ViT-S+/16 frozen CLS + multinomial logistic regression','checkpointSha256':'4057cbaaad8c16657adb09d6815f28d4164eeba30532fde23f0d17313124caea','featureDimension':384,'classOrder':classes,'weights':model.coef_[order].tolist(),'bias':model.intercept_[order].tolist(),'mean':mean.tolist(),'scale':scale.tolist(),'c':best,'classWeight':'balanced','maxIter':5000,'seed':42,'featureNormalization':'L2 normalize, center by training mean, divide by 1/sqrt(384)','trainingImages':len(train),'trainingGroups':len(set(groups))}
(EXP/'weights'/'dinov3_classifier_head.json').write_text(json.dumps(head,separators=(',',':')),encoding='utf-8')
result={'splitCounts':{'train':len(train),'validation':len(val)},'classCounts':{s:dict(Counter(r['canonical_label'] for r in rows if r['split']==s)) for s in ('train','validation')},'groupCounts':{'train':len({r['group_id'] for r in train}),'validation':len({r['group_id'] for r in val})},'groupDisjoint':not bool({r['group_id'] for r in train}&{r['group_id'] for r in val}),'seed':42,'folds':folds,'cGrid':grid,'cvMacroF1ByC':{k:[round(v,6) for v in vals] for k,vals in scores.items()},'meanCVMacroF1ByC':{k:float(np.mean(v)) for k,v in scores.items()},'selectedC':best,'classWeight':'balanced (train counts 19/38/71; imbalance supports weighting)','trainingSecondsIncludingGroupedCVAndFit':time.perf_counter()-start,'validation':metrics,'classifier':'scikit-learn LogisticRegression multinomial with balanced class weights; max_iter=5000','testRowsAccessed':False}
(EXP/'reports'/'training_metrics.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
