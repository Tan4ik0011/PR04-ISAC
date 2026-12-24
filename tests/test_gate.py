from eval.gate import passes

def test_quality_gate_detects_degradation():
    accepted = {"correct":True,"match":True}
    wrong_input = {"correct":True,"match":False}
    assert passes([accepted]*5+[wrong_input])
    assert not passes([accepted]*4+[wrong_input]*2)
    assert not passes([accepted]*5+[{"correct":False,"match":False}])
    assert not passes([accepted]*5)
