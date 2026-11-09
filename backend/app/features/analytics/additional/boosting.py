"""CPU-only named boosting libraries and safe numeric tree representations."""
import json
import tempfile
from pathlib import Path
import numpy as np
from sklearn.base import BaseEstimator,ClassifierMixin,clone
from sklearn.preprocessing import LabelEncoder


class EncodedTargetClassifier(ClassifierMixin,BaseEstimator):
    """XGBoost requires integer classes; retain public native string labels."""
    def __init__(self,model):self.model=model
    def fit(self,x,y):
        self.n_features_in_=x.shape[1]
        self.encoder_=LabelEncoder().fit(y);self.classes_=self.encoder_.classes_
        self.model_=clone(self.model);self.model_.fit(x,self.encoder_.transform(y));return self
    def predict(self,x):return self.encoder_.inverse_transform(self.model_.predict(x).astype(int))
    def predict_proba(self,x):return self.model_.predict_proba(x)


def make(method,p):
    classifier=method.endswith('_classification')
    if method.startswith('xgboost_'):
        from xgboost import XGBClassifier,XGBRegressor
        cls=XGBClassifier if classifier else XGBRegressor
        model=cls(n_estimators=p['iterations'],max_depth=p['max_depth'],learning_rate=p['learning_rate'],random_state=p['seed'],n_jobs=1,tree_method='hist',device='cpu',verbosity=0)
        return EncodedTargetClassifier(model) if classifier else model
    if method.startswith('lightgbm_'):
        from lightgbm import LGBMClassifier,LGBMRegressor
        cls=LGBMClassifier if classifier else LGBMRegressor
        return cls(n_estimators=p['iterations'],max_depth=p['max_depth'],learning_rate=p['learning_rate'],random_state=p['seed'],n_jobs=1,device_type='cpu',verbosity=-1)
    from catboost import CatBoostClassifier,CatBoostRegressor
    cls=CatBoostClassifier if classifier else CatBoostRegressor
    return cls(iterations=p['iterations'],depth=p['max_depth'],learning_rate=p['learning_rate'],random_seed=p['seed'],thread_count=1,task_type='CPU',verbose=False,allow_writing_files=False)


def _flatten(root,format):
    result={'left':[],'right':[],'feature':[],'threshold':[],'values':[],'comparison':'lt' if format=='xgb' else 'le'}
    def visit(node):
        i=len(result['left'])
        for key,value in [('left',-1),('right',-1),('feature',0),('threshold',0.),('values',0.)]:result[key].append(value)
        leaf='leaf' in node if format=='xgb' else 'leaf_value' in node
        if leaf:result['values'][i]=float(node['leaf'] if format=='xgb' else node['leaf_value']);return i
        feature=int(str(node['split']).removeprefix('f')) if format=='xgb' else int(node['split_feature'])
        result['feature'][i]=feature;result['threshold'][i]=float(node['split_condition'] if format=='xgb' else node['threshold'])
        if format=='xgb':
            children={child['nodeid']:child for child in node['children']};left,right=children[node['yes']],children[node['no']]
        else:left,right=node['left_child'],node['right_child']
        result['left'][i]=visit(left);result['right'][i]=visit(right);return i
    visit(root);return result


def _leaf(tree,x):
    node=0
    for _ in tree['left']:
        if tree['left'][node]<0:return tree['values'][node]
        go_left=x[tree['feature'][node]]<tree['threshold'][node] if tree['comparison']=='lt' else x[tree['feature'][node]]<=tree['threshold'][node]
        node=tree['left'][node] if go_left else tree['right'][node]
    raise ValueError('Invalid trusted numeric tree')


def encode(model,features):
    if isinstance(model,EncodedTargetClassifier):model=model.model_
    name=type(model).__name__;zero=np.zeros((1,features))
    if name.startswith('XGB'):
        trees=[_flatten(json.loads(value),'xgb') for value in model.get_booster().get_dump(dump_format='json')]
        raw=np.asarray(model.predict(zero,output_margin=True)).reshape(-1);groups=len(raw)
        summed=np.array([sum(_leaf(tree,zero[0]) for tree in trees[i::groups]) for i in range(groups)])
        return {'kind':'boosted','trees':trees,'intercept':(raw-summed).tolist(),'groups':groups,'float32_input':True}
    if name.startswith('LGBM'):
        data=model.booster_.dump_model();trees=[_flatten(row['tree_structure'],'lgb') for row in data['tree_info']]
        raw=np.asarray(model.predict(zero,raw_score=True)).reshape(-1);groups=len(raw)
        summed=np.array([sum(_leaf(tree,zero[0]) for tree in trees[i::groups]) for i in range(groups)])
        return {'kind':'boosted','trees':trees,'intercept':(raw-summed).tolist(),'groups':groups,'float32_input':False}
    if name.startswith('CatBoost'):
        with tempfile.TemporaryDirectory(prefix='prism-catboost-state-') as folder:
            path=Path(folder)/'model.json';model.save_model(str(path),format='json');data=json.loads(path.read_text())
        flat={row['feature_index']:row['flat_feature_index'] for row in data['features_info']['float_features']}
        raw=np.asarray(model.predict(zero,prediction_type='RawFormulaVal')).reshape(-1);groups=len(raw)
        trees=[]
        for tree in data['oblivious_trees']:
            splits=tree.get('splits') or []
            if any(split['split_type']!='FloatFeature' for split in splits):raise ValueError('Only numeric CatBoost scenario splits are supported')
            trees.append({'features':[flat[split['float_feature_index']] for split in splits],'thresholds':[float(split['border']) for split in splits],'leaves':tree['leaf_values']})
        state={'kind':'catboost_numeric','trees':trees,'groups':groups,'tree_scale':float(data['scale_and_bias'][0])}
        summed=predict_raw(state,zero[0]);state['intercept']=(raw-summed).tolist();return state
    return None


def predict_raw(state,x):
    k=state['groups'];raw=np.zeros(k)
    if state['kind']=='boosted':
        if state['float32_input']:x=x.astype(np.float32)
        for index,tree in enumerate(state['trees']):raw[index%k]+=_leaf(tree,x)
    else:
        x=x.astype(np.float32)
        for tree in state['trees']:
            leaf=sum((1<<i) for i,(feature,threshold) in enumerate(zip(tree['features'],tree['thresholds'])) if x[feature]>threshold)
            raw+=np.asarray(tree['leaves'][leaf*k:(leaf+1)*k])*state['tree_scale']
    return raw+np.asarray(state.get('intercept',np.zeros(k)))
