"""FRIDAY public-text review demonstration. No source execution or file access."""
import ast
from dataclasses import dataclass
MAX_CHARS = 20000

@dataclass(frozen=True)
class Review:
    accepted: bool
    summary: str
    findings: tuple = ()
    proposed_tests: tuple = ()
    executed: bool = False

def review_text(source, *, public_text=False, reviewed=False):
    if public_text is not True or reviewed is not True:
        return Review(False, "Explicit public-text review required.")
    if type(source) is not str or not source.strip() or len(source)>MAX_CHARS:
        return Review(False, "Missing or unbounded source text.")
    try:
        tree=ast.parse(source,filename="<submitted-text>")
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return Review(False, "Source cannot be safely parsed.")
    findings=[]
    tests=[]
    funcs=[n for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
    for n in ast.walk(tree):
        if isinstance(n,ast.ExceptHandler) and n.type is None:
            findings.append((n.lineno,"Bare exception handler: consider narrower error handling."))
        elif isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
            if (n.end_lineno or n.lineno)-n.lineno>50:
                findings.append((n.lineno,"Long function: consider decomposing responsibilities."))
            if n.name.startswith("__") and n.name.endswith("__"):
                continue
            tests.append("Exercise normal, boundary and error cases for "+n.name+".")
    return Review(True,f"Parsed Python text; {len(funcs)} function definitions. Source not executed.",
                  tuple(sorted(findings)[:30]),tuple(tests[:30]))

def self_test():
    from unittest.mock import patch
    def forbidden(*a,**k):
        raise AssertionError("External or source execution must not occur.")
    cases=[
        ("def add(a,b):\n    return a+b\n",True,True,True),
        ("def broken(\n",True,True,False),
        ("",True,True,False),
        ("x"*20001,True,True,False),
        (None,True,True,False),
        ("pass",False,True,False),
        ("pass",True,False,False),
        ("pass",1,True,False),
        ("pass",True,1,False),
        ("raise RuntimeError('must not run')",True,True,True),
        ("async def f():\n    return 3\n",True,True,True),
        ("try:\n    pass\nexcept:\n    pass\n",True,True,True),
    ]
    # No input code is executed; external calls are prohibited in this test.
    with patch("socket.socket",side_effect=forbidden),patch("subprocess.Popen",side_effect=forbidden):
        for src,pub,rev,ok in cases:
            result=review_text(src,public_text=pub,reviewed=rev)
            assert result.accepted is ok and result.executed is False
        assert review_text(cases[0][0],public_text=True,reviewed=True).proposed_tests
        assert review_text(cases[-1][0],public_text=True,reviewed=True).findings
    print("14/14 synthetic FRIDAY public-text review checks passed; no source execution.")

if __name__=="__main__":
    self_test()

