"""Offline VISION five-role cloud routing preview. No provider calls or privileges."""
from dataclasses import dataclass, replace

LOCAL = "nemotron-3-nano:4b-q4_K_M"
PROVIDER = "Cloudflare Workers AI"
MODELS = {
    "VISION": "@cf/openai/gpt-oss-120b",
    "JARVIS": "@cf/zai-org/glm-4.7-flash",
    "FRIDAY": "@cf/qwen/qwen2.5-coder-32b-instruct",
    "EDITH": "@cf/qwen/qwen3.8-27b",
    "ULTRON": "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
}
@dataclass(frozen=True)
class Request:
    role: str = "VISION"
    public_text: bool = False
    opt_in: bool = False
    reviewed: bool = False
    online: bool = False
    purpose: str = "advice"
    stopped: bool = False
    uncertain: bool = False
    estimated_neurons: int = 0

@dataclass(frozen=True)
class SyntheticEvidence:
    provider: str
    model: str
    eligible: bool
    free_hard_ceiling: bool
    remaining_shared_neurons: int
    checked: int
    expiry: int

def plan(r, e=None, now=0):
    if not isinstance(r, Request) or r.role not in MODELS:
        return ("refuse", None)
    if r.stopped is not False or r.uncertain is not False:
        return ("stop", None)
    if r.purpose not in ("advice", "chat", "public_code_review"):
        return ("refuse", None)
    if not all(v is True for v in (r.public_text, r.opt_in, r.reviewed, r.online)):
        return ("local-preview", LOCAL)
    if type(r.estimated_neurons) is not int or not 0 < r.estimated_neurons <= 10000:
        return ("local-preview", LOCAL)
    model = MODELS[r.role]
    if not (isinstance(e, SyntheticEvidence) and e.provider == PROVIDER
            and e.model == model and e.eligible is True and e.free_hard_ceiling is True
            and type(e.remaining_shared_neurons) is int
            and r.estimated_neurons <= e.remaining_shared_neurons <= 10000
            and all(type(x) is int for x in (now, e.checked, e.expiry))
            and 0 <= e.checked <= now < e.expiry and now-e.checked <= 300):
        return ("local-preview", LOCAL)
    return ("cloud-preview", model)

def outcome(previous, r, result, proposed_tools=False):
    if not isinstance(r, Request) or r.role not in MODELS:
        return ("refuse", None)
    if r.stopped is not False or r.uncertain is not False or result == "uncertain":
        return ("stop", None)
    if proposed_tools is not False or r.purpose not in ("advice", "chat", "public_code_review"):
        return ("refuse", None)
    if previous == ("cloud-preview", MODELS[r.role]):
        if result == "success" and all(v is True for v in (r.public_text,r.opt_in,r.reviewed,r.online)):
            return previous
        if result in ("success","offline","timeout","quota","error","malformed"):
            return ("local-preview", LOCAL)
    if previous == ("local-preview", LOCAL) and result == "success":
        return previous
    return ("refuse", None)

def self_test():
    from unittest.mock import patch
    n=0
    def check(actual, expected):
        nonlocal n
        assert actual == expected, (actual, expected)
        n+=1
    def forbidden(*args, **kwargs):
        raise AssertionError("external operations forbidden")
    with patch("socket.socket", side_effect=forbidden), patch("subprocess.Popen", side_effect=forbidden):
        for role, model in MODELS.items():
            r=Request(role, True, True, True, True, estimated_neurons=50)
            e=SyntheticEvidence(PROVIDER,model,True,True,100,990,1100)
            cloud=("cloud-preview",model)
            local=("local-preview",LOCAL)
            check(plan(r,e,1000),cloud)
            check(plan(r,None,1000),local)
            for field in ("public_text","opt_in","reviewed","online"):
                check(plan(replace(r,**{field:False}), e,1000),local)
                check(plan(replace(r,**{field:1}), e,1000),local)
            for bad in (replace(e,eligible=False),replace(e,free_hard_ceiling=False),
                        replace(e,remaining_shared_neurons=49),replace(e,remaining_shared_neurons=True),
                        replace(e,remaining_shared_neurons=10001),replace(e,checked=600),
                        replace(e,checked=1001),replace(e,expiry=1000),
                        replace(e,provider="other"),replace(e,model="wrong")):
                check(plan(r,bad,1000),local)
            for units in (0,True,10001):
                check(plan(replace(r,estimated_neurons=units),e,1000),local)
            for purpose in ("tool","automation","file","device_action"):
                check(plan(replace(r,purpose=purpose),e,1000),("refuse",None))
            check(plan(replace(r,stopped=True),e,1000),("stop",None))
            check(plan(replace(r,uncertain=True),e,1000),("stop",None))
            for result in ("offline","timeout","quota","error","malformed"):
                check(outcome(cloud,r,result),local)
            check(outcome(cloud,r,"success"),cloud)
            check(outcome(cloud,replace(r,reviewed=False),"success"),local)
            check(outcome(cloud,r,"success",True),("refuse",None))
            check(outcome(cloud,r,"uncertain"),("stop",None))
            check(outcome(local,r,"error"),("refuse",None))
            check(outcome(("cloud-preview","wrong"),r,"success"),("refuse",None))
        check(plan(Request(role="unknown")),("refuse",None))
    print(f"{n}/{n} synthetic checks passed; no inference or tool execution.")
if __name__=="__main__":
    self_test()

