import json, urllib.request
BASE = "http://127.0.0.1:8000"
def call(path, method="GET", payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(BASE+path, data=data, method=method, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=15) as res: return json.loads(res.read().decode())
def main():
    checks=[]
    checks.append(("health", call("/api/health").get("status")=="ok"))
    checks.append(("scholarships", len(call("/api/scholarships").get("items",[]))>0))
    checks.append(("opportunity matching", len(call("/api/opportunities","POST",{"state":"Maharashtra","level":"Undergraduate"}).get("items",[]))>0))
    checks.append(("checklist", len(call("/api/checklist","POST",{"process":"scholarship","language":"English"}).get("checklist",[]))>=4))
    checks.append(("chat", bool(call("/api/chat","POST",{"question":"What is the attendance requirement?","language":"English"}).get("answer"))))
    ticket=call("/api/tickets","POST",{"name":"Demo Student","email":"demo@example.com","category":"Demo","message":"Please help with the sample process."})
    checks.append(("ticket create and track", call("/api/tickets/"+ticket["id"]).get("id")==ticket["id"]))
    for name,ok in checks: print(("PASS" if ok else "FAIL")+"  "+name)
    if not all(ok for _,ok in checks): raise SystemExit(1)
if __name__=="__main__": main()
