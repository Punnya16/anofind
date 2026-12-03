import pandas as pd
from app.services.profiling import profile_dataframe
from app.services.quality import validate
from app.services.detection import statistical_anomalies, ml_anomalies
from app.services.drift import compare_frames

def test_profile_missing_duplicates():
    df=pd.DataFrame({'x':[1,2,None,2],'label':['a','b','c','b']})
    p=profile_dataframe(df)
    assert p['row_count']==4 and p['missing_cells']==1 and p['duplicate_rows']==1
    assert p['completeness_pct']==87.5

def test_quality_rules_and_weighted_score():
    df=pd.DataFrame({'email':['ok@example.com','bad',None],'amount':[2,-1,3]})
    rules=[{'name':'Email','type':'email','column':'email','weight':1},{'name':'nonnegative','type':'min','column':'amount','value':0,'weight':1}]
    results,score=validate(df,rules)
    assert results[0]['failed_count']==2 and results[1]['failed_count']==1
    assert score==50.0

def test_iqr_finds_injected_outlier():
    f=statistical_anomalies(pd.DataFrame({'x':[1,2,2,3,3,4,100]}),'iqr')
    assert any(x['row_index']==6 for x in f)

def test_zscore_finds_injected_outlier():
    f=statistical_anomalies(pd.DataFrame({'x':[1,2,2,3,3,4,100]}),'zscore',2)
    assert any(x['row_index']==6 for x in f)

def test_ml_detectors_return_flagged_observation():
    df=pd.DataFrame({'x':[0.1,.2,.15,.12,.18,.11,.17,.14,30.0], 'y':[1,1.1,.9,1.05,.95,1.02,.98,.97,40.]})
    assert ml_anomalies(df,'isolation_forest',.12)
    assert ml_anomalies(df,'lof',.12,3)

def test_drift_detects_numeric_shift():
    result=compare_frames(pd.DataFrame({'value':[1,2,3,4,5]*30}),pd.DataFrame({'value':[100,110,120,130,140]*30}),.1)
    assert result['columns'][0]['drifted'] is True

def test_drift_schema_and_missingness():
    result=compare_frames(pd.DataFrame({'a':[1,None], 'old':[1,2]}),pd.DataFrame({'a':[1,1], 'new':[1,2]}),.1)
    assert result['schema_changes']['added']==['new'] and result['schema_changes']['removed']==['old']

def test_extended_quality_rules():
    df=pd.DataFrame({'id':['a','a','c'],'created':['2000-01-01','bad-date','2099-01-01'],'left':['x','y','z'],'right':['x','q','z']})
    results,score=validate(df,[{'name':'unique','type':'unique','column':'id'},{'name':'valid date','type':'valid_date','column':'created'},{'name':'freshness','type':'freshness','column':'created','max_age_days':30},{'name':'consistent','type':'consistency_equals','column':'left','other_column':'right'}])
    assert [r['failed_count'] for r in results]==[2,1,2,1]
