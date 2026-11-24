import importlib.util


def load():
    spec = importlib.util.spec_from_file_location("calc", "/app/calc.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_add_unchanged():
    assert load().add(2, 3) == 5


def test_multiply():
    calc = load()
    assert calc.multiply(3, 4) == 12
    assert calc.multiply(-2, 5) == -10
    assert calc.multiply(0, 7) == 0
