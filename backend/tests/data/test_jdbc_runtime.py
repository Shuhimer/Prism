"""First-use concurrency and signal ownership of embedded JDBC JVMs."""
from concurrent.futures import ThreadPoolExecutor
import sys,time
from app.features.connections.jvm import ensure_jvm


def test_concurrent_first_use_starts_one_jvm_and_retains_python_signal_handlers(monkeypatch):
    class Runtime:
        started=False
        calls=[]
        jars=[]
        @classmethod
        def isJVMStarted(cls):return cls.started
        @classmethod
        def startJVM(cls,*args,**kwargs):
            cls.calls.append((args,kwargs));time.sleep(.02);cls.started=True
        @classmethod
        def addClassPath(cls,path):cls.jars.append(path)
    monkeypatch.setitem(sys.modules,'jpype',Runtime)
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert all(value is Runtime for value in pool.map(ensure_jvm,[f'driver-{i}.jar' for i in range(8)]))
    assert len(Runtime.calls)==1
    arguments,options=Runtime.calls[0]
    assert arguments==('-Xrs',) and options['interrupt'] is False
    assert options['convertStrings'] is True
    assert len(Runtime.jars)==7
