import pytest
from app.services.scoring import calculate_score

def test_weighted_domain_and_overall_score():
    result=calculate_score([{"id":"1","domain":"A","weight":2,"maturity":4,"note":""},{"id":"2","domain":"B","weight":1,"maturity":2,"note":""}])
    assert result["overall"]==83.3
    assert result["domains"]["A"]["score"]==100
    assert result["domains"]["B"]["score"]==50

def test_na_excluded_requires_justification():
    result=calculate_score([{"id":"1","domain":"A","weight":2,"maturity":None,"na":True,"note":"Out of scope"}])
    assert result["overall"]==0 and result["breakdown"][0]["maximum"]==0
    with pytest.raises(ValueError,match="justification"):
        calculate_score([{"id":"1","domain":"A","weight":1,"maturity":None,"na":True,"note":""}])

def test_incomplete_assessment_is_rejected():
    with pytest.raises(ValueError,match="Unanswered"):
        calculate_score([{"id":"1","domain":"A","weight":1,"maturity":None,"na":False,"note":""}])
