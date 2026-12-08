import pytest
import math
from calculations.calculations import Calculations


@pytest.fixture
def a_koef():
    return 1

@pytest.fixture
def b_koef():
    return 2

@pytest.mark.parametrize(
    "a, b, expected_value", 
    [
        (1, 2, 3),
        (3, 4, 7),
        (10, -2, 8)     
    ]
)
def test_param_sum(a,b, expected_value):
    assert Calculations.add(a,b) == expected_value

@pytest.mark.parametrize(
    "x, eps", 
    [
        (i /10.0, 0.001) for i in range(10)    
    ]
)
def test_param_transform(x, eps,a_koef, b_koef):
    assert math.fabs(Calculations.div(Calculations.sub(Calculations.add(Calculations.mul(a_koef,x),b_koef), b_koef), a_koef) - x) < eps

def test_sum_one(): # тест с контекстной ошибкой 
    assert Calculations.add(3,-3) == 1

def test_sum_two():
    assert Calculations.add(3,-3) < 1

def test_div():
    assert Calculations.div(3,0) == None



@pytest.mark.parametrize(
    "x, eps",
    [
        (3.0 + i /10.0, 0.001) for i in range(10)    
    ]
    )
class TestCalculations:

    @pytest.fixture
    def a_k(self):
        return 0.5

    @pytest.fixture
    def b_k(self):
        return 0.5
    
    def test_class_transform(self,x, eps,a_k, b_k):
        assert math.fabs(Calculations.div(Calculations.sub(Calculations.add(Calculations.mul(a_k,x),b_k), b_k), a_k) - x) < eps
 