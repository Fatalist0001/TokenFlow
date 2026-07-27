import sys


def _print(*args, **kwargs):
    print(*args, **kwargs, file=sys.stdout)
    sys.stdout.flush()


def _len(obj):
    if hasattr(obj, "__len__"):
        return obj.__len__()
    if isinstance(obj, str):
        return len(obj)
    if isinstance(obj, (list, tuple, dict, set)):
        return len(obj)
    raise TypeError(f"Object of type {type(obj).__name__} has no len()")


def _range(*args):
    return list(range(*args))


def _input(prompt=""):
    return input(prompt)


def _int(x):
    return int(x)


def _float(x):
    return float(x)


def _str(x):
    return str(x)


def _type(x):
    return type(x).__name__


BUILTINS = {
    "print": _print,
    "len": _len,
    "range": _range,
    "input": _input,
    "int": _int,
    "float": _float,
    "str": _str,
    "type": _type,
}
