"""A populated report and an unsampled 20,000-point scatter fixture."""
import csv
import io
import math


def seed(review,client):
    buffer=io.StringIO();writer=csv.writer(buffer)
    writer.writerow(['category','x','y','cohort']+[f'measure_{i}' for i in range(10)])
    for i in range(20000):writer.writerow([f'C{i%12}',i,math.sin(i/97)*100+i/200,'G'+str(i%4),*[(i*(j+1))%1009 for j in range(10)]])
    dataset=review.upload(client,'Rendering review 20k rows.csv',buffer.getvalue().encode())
    widgets=[{'id':f'chart-{i}','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
              'layout':{'x':i%3*380,'y':i//3*300,'w':360,'h':280,'z':i+1},
              'config':{'kind':'bar','title':f'Metric {i+1}','x':'category','y':f'measure_{i%10}','aggregation':'sum','color':'#6c5ce7'}} for i in range(20)]
    client.put('/api/dashboards/rendering-review',json={'name':'Twenty live metrics','widgets':widgets}).raise_for_status()
    point={'id':'points','kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
           'layout':{'x':0,'y':0,'w':900,'h':550,'z':1},'config':{'kind':'scatter','title':'20,000 original points','x':'x','y':'y','group':'cohort','point_mode':'full','color':'#6c5ce7'}}
    client.put('/api/dashboards/rendering-gpu',json={'name':'Original point rendering','widgets':[point]}).raise_for_status()
    return dataset
