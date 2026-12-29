"""Correctness cases and realistic, deterministic workload builders for Phase 8."""
import random

def cases(fid):
    rows={
    "LTS_031":[([{"site":"a","sensor":"x"},{"site":"a","sensor":"x"},{"site":"b","sensor":"y"}],[("a","x")]),([],[])],
    "LTS_032":[(["prod","Prod","prod"],["prod"]),([],[])],
    "LTS_033":[([{ "principal":"u","resource":"r","action":"read"}],[("u","r","read")]),([],[])],
    "LTS_034":[([{ "license":"MIT"},{"license":"GPL"}],["GPL"]),([],[])],
    "LTS_035":[([{ "sensor":"a","region":"r","day":1},{"sensor":"a","region":"r","day":1},{"sensor":"b","region":"s","day":1}]),([],)],
    "NL_031":[([(0,0,2,2),(1,1,3,3),(2,0,4,2),(4,0,5,1)]),([],)],
    "NL_032":[([{ "bay":"a","start":0,"end":3}],[{"bay":"a","start":2,"end":4},{"bay":"b","start":0,"end":5}]),([],[])],
    "NL_033":[([{ "device":"d","version":1}],[{"device":"d","version":1},{"device":"d","version":1}]),([],[])],
    "NL_034":[([(0,0),(1,1),(3,0)],1),([],1)],
    "NL_035":[([ ["a","b"],["c"],["b"] ]),([],)],
    "LI_031":[([0.0,1.5,-2.0],1.25,0.5),([],1.0,0.0)],
    "LI_032":[(100.0,0.01,3),(0.0,0.0,0)],
    "LI_033":[(["abc","12x","z9"],r"\d"),([],r"[")],
    "LI_034":[([[1,2],[3,4]],[0.5,2]),([],[])],
    "LI_035":[([__import__("datetime").datetime(2024,1,2)],"%Y-%m"),([],"%Y")],
    "RL_031":[([("p",2),("x",1),("p",3)],[{"id":"p","name":"first"},{"id":"p","name":"second"}]),([],[])],
    "RL_032":[(["a","b","a"],[{"recipient":"a","channel":"push"}],"email"),([],[],"email")],
    "RL_033":[(["a","b","a"],[("a",2),("a",3),("b",1)]),([],[])],
    "RL_034":[(["x","z","x"],[("x","first"),("x","second")]),([],[])],
    "RL_035":[([("cold",2),("hot",3)],[ ("cold",1.5),("hot",2.0)]),([],[])],
    }
    return rows[fid]

def build(fid,n,r):
    if fid=="LTS_031":
        enabled=[(f"s{i%max(1,n//10)}",f"x{i%13}") for i in range(max(1,n//20))]; return ([{"site":f"s{i%max(1,n//10)}","sensor":f"x{i%17}"} for i in range(n)],enabled)
    if fid=="LTS_032": return ([f"env-{i%max(1,n//8)}" for i in range(n)],[f"env-{i}" for i in range(max(1,n//16))])
    if fid=="LTS_033":
        allowed=[(f"u{i}",f"r{i%11}","read") for i in range(max(1,n//8))]; return ([{"principal":f"u{i%max(1,n//2)}","resource":f"r{i%11}","action":"read"} for i in range(n)],allowed)
    if fid=="LTS_034": return ([{"license":f"lic-{i%41}"} for i in range(n)],[f"lic-{i}" for i in range(max(1,n//10))])
    if fid=="LTS_035": return ([{"sensor":f"s{i%20}","region":f"r{i%60}","day":i%31} for i in range(n)],)
    if fid=="NL_031": return ([(i*3,i*2,i*3+4,i*2+5) for i in range(n)],)
    if fid=="NL_032": return ([{"bay":f"b{i%12}","start":i*3,"end":i*3+4} for i in range(n)],[{"bay":f"b{i%12}","start":i*2,"end":i*2+3} for i in range(n)])
    if fid=="NL_033": return ([{"device":f"d{i%max(1,n//2)}","version":i%5} for i in range(n)],[{"device":f"d{i%max(1,n//2)}","version":i%5} for i in range(n)])
    if fid=="NL_034": return ([(i*0.7,(i*7)%103) for i in range(n)],1.0)
    if fid=="NL_035": return ([[f"svc-{(i+j)%max(1,n//4)}" for j in range(4)] for i in range(n)],)
    if fid=="LI_031": return ([r.uniform(-100,100) for _ in range(n)],1.0003,-0.125)
    if fid=="LI_032": return (1000.0,0.0007,n)
    if fid=="LI_033": return ([f"record-{i}-x{i%9}" for i in range(n)],r"\d{1,2}")
    if fid=="LI_034": return ([[r.random() for _ in range(12)] for _ in range(n)],[i/78 for i in range(12)])
    if fid=="LI_035":
        import datetime; return ([datetime.datetime(2025,1,1)+datetime.timedelta(minutes=i) for i in range(n)],"%Y-%m-%dT%H:%M")
    if fid=="RL_031": return ([(f"p{i%max(1,n//4)}",i%7+1) for i in range(n)],[{"id":f"p{i}","name":f"product-{i}"} for i in range(max(1,n//4))])
    if fid=="RL_032": return ([f"user-{i%max(1,n//3)}" for i in range(n)],[{"recipient":f"user-{i}","channel":f"ch-{i%3}"} for i in range(max(1,n//3))],"default")
    if fid=="RL_033": return ([f"reg-{i%max(1,n//5)}" for i in range(n)],[(f"reg-{i%max(1,n//5)}",i%8) for i in range(n)])
    if fid=="RL_034": return ([f"evt-{i%max(1,n//5)}" for i in range(n)],[(f"evt-{i}",f"message-{i}") for i in range(max(1,n//5))])
    if fid=="RL_035": return ([(f"class-{i%max(1,n//5)}",i%20) for i in range(n)],[(f"class-{i}",i*0.01) for i in range(max(1,n//5))])
    raise KeyError(fid)

SPECS={}
for _fid in [f"{p}_{i:03}" for p in ("LTS","NL","LI","RL") for i in range(31,36)]:
    sizes=(12,80,400) if _fid.startswith(("NL_","RL_")) else (12,120,1200)
    SPECS[_fid]={"contract":cases(_fid),"workloads":[(n,f"n={n}; deterministic generated workload") for n in sizes],"build":lambda n,r,fid=_fid:build(fid,n,r)}

# Revised predeclared cases/builders for tasks refined after inventory review.
_old_cases=cases
_old_build=build
def cases(fid):
    revised={
      "NL_031":[(["cat","bat","cats","dog"],),([] ,)],
      "NL_032":[([[1,2,3],[4,5,6],[7,8,9]],),([] ,)],
      "NL_034":[([b"abcdef",b"xxcde",b"zzzz"],),([] ,)],
      "LI_031":[(["e\u0301","ABC"],"NFC"),([],"NFD")],
      "LI_032":[(["2024-01-01T12:00:00+02:00","2024-01-01T10:00:00"],60),([],0)],
      "LI_033":[(["<x>","a&b"],True),([],False)],
      "LI_034":[(["a%20b","x%2Fy"],"/"),([],"")],
      "LI_035":[(["{\"x\":1.2}","[]"],),([] ,)],
      "RL_031":[(["10.1.2.3","192.0.2.1"],[("10.0.0.0/8","private"),("10.1.0.0/16","subnet")]),([],[])],
      "RL_032":[(["fr-CA","de"],{"fr-CA":["fr"],"de":["en"]},{"fr":"bonjour","en":"hello"}),([],{}, {})],
      "RL_033":[(["a","b","a",None,"b"],),([] ,)],
      "RL_034":[([("u","read"),("u","write")],[("*","read",1,"allow"),("u","*",2,"deny")]),([],[])],
      "RL_035":[(["a.tar.gz","x.py","none"],[(".gz","gzip"),(".tar.gz","tar-gzip"),(".py","python")],"unknown"),([],[],"unknown")],
    }
    return revised[fid] if fid in revised else _old_cases(fid)
def build(fid,n,r):
    if fid=="NL_031": return (["token-%d-%s"%(i//3,chr(97+i%26)) for i in range(n)],)
    if fid=="NL_032": return ([[r.randrange(10) for _ in range(n)] for _ in range(max(1,n//2))],)
    if fid=="NL_034": return ([bytes([i%256,(i+1)%256,(i+2)%256])*4 for i in range(n)],)
    if fid=="LI_031": return (["Cafe\u0301-%d"%i for i in range(n)],"NFC")
    if fid=="LI_032": return (["2024-01-%02dT10:%02d:00+00:00"%(i%28+1,i%60) for i in range(n)],17)
    if fid=="LI_033": return (["<item id=\"%d\">A&B</item>"%i for i in range(n)],True)
    if fid=="LI_034": return (["/path/segment%%20%d?q=%%2F"%i for i in range(n)],"replace")
    if fid=="LI_035": return (["{\"id\":%d,\"value\":%d.125}"%(i,i%99) for i in range(n)],)
    if fid=="RL_031": return (["10.%d.%d.%d"%(i%256,(i*7)%256,i%254+1) for i in range(n)],[("10.0.0.0/8","private")]+[("10.%d.0.0/16"%(i%256),"subnet-%d"%i) for i in range(max(1,n//8))])
    if fid=="RL_032":
        loc=["loc-%d"%(i%max(1,n//3)) for i in range(n)]; fb={"loc-%d"%i:["lang-%d"%(i%12),"en"] for i in range(max(1,n//3))}; tm={"lang-%d"%i:"text-%d"%i for i in range(12)}; tm["en"]="fallback"; return (loc,fb,tm)
    if fid=="RL_033": return ([None if i%11==0 else "key-%d"%(i%max(1,n//3)) for i in range(n)],)
    if fid=="RL_034": return ([("user-%d"%(i%30),"act-%d"%(i%5)) for i in range(n)],[("*","act-%d"%i,1,"allow") for i in range(5)]+[("user-%d"%i,"*",2,"deny") for i in range(max(1,n//20))])
    if fid=="RL_035": return (["archive-%d.tar.gz"%i if i%2 else "module-%d.py"%i for i in range(n)],[(".gz","gzip"),(".tar.gz","tar-gzip"),(".py","python")],"unknown")
    return _old_build(fid,n,r)
for _fid in SPECS:
    SPECS[_fid]["contract"]=cases(_fid)
