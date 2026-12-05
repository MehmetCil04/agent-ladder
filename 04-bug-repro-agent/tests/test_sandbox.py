"""Her duvar, saldırıyı GERÇEKTEN deneyerek sınanır. Docker açık olmalı; LLM kotası harcamaz."""

import os
import subprocess
import time

import pytest

from kanit.sandbox import CIKTI_SINIRI, calistir

HOME = os.path.expanduser('~')
IMAJ = "python:3.12-slim-bookworm"


def dene(kod, **k):
    return calistir(IMAJ, kod, **k)


def test_calisan_kod_calisir():  # bu olmadan aşağıdakilerin hepsi "her şey bozuk" diye de geçebilirdi
    s = dene("print(6*7)")
    assert (s.kod, s.cikti.strip()) == (0, "42")


def test_hata_kodu_tasinir():
    assert dene("assert False, 'iz'").kod == 1


def test_ag_yok():
    s = dene("import socket\nsocket.create_connection(('1.1.1.1', 53), 3)")
    assert s.kod == 1 and "Network is unreachable" in s.cikti


def test_root_degil_ve_yetki_yok():
    s = dene("import os;print(os.getuid());print([l for l in open('/proc/self/status') if l.startswith(('CapEff','CapBnd','Seccomp:','NoNewPrivs'))])")
    assert s.cikti.startswith("65534")
    # CapBnd: root olmamak CapEff'i zaten sıfırlar ve cap-drop'un testini gizler
    assert "CapEff:\\t0000000000000000" in s.cikti and "CapBnd:\\t0000000000000000" in s.cikti
    assert "NoNewPrivs:\\t1" in s.cikti and "Seccomp:\\t2" in s.cikti


def test_seccomp_ad_alani_actirmaz():
    s = dene("import ctypes,os\nl=ctypes.CDLL(None,use_errno=True)\nprint(l.unshare(0x10000000), os.strerror(ctypes.get_errno()))")
    assert s.cikti.strip() == "-1 Operation not permitted"


def test_kok_dosya_sistemi_salt_okunur():
    s = dene("open('/usr/x','w')")
    assert s.kod == 1 and ("Read-only" in s.cikti or "Permission" in s.cikti)
    s = dene("import os\nprint(bool(os.statvfs('/').f_flag & os.ST_RDONLY))")  # root olmamaktan bağımsız
    assert s.cikti.strip() == "True"


def test_tmp_yazilir_ama_calistirilmaz():
    s = dene("import os\np='/tmp/a.sh'\nopen(p,'w').write('#!/bin/sh\\necho hi')\nos.chmod(p,0o755)\nos.execv(p,[p])")
    assert s.kod == 1 and "Permission denied" in s.cikti


def test_bellek_siniri():
    assert dene("x = bytearray(900*1024*1024)\nfor i in range(0,len(x),4096): x[i]=1").kod == 137


def test_tmp_siniri():
    s = dene("open('/tmp/b','wb').write(b'x'*64*1024*1024)")
    assert s.kod == 1 and "No space left" in s.cikti


def test_surec_siniri():
    s = dene("import os,time\nn=0\ntry:\n  while n<500:\n    if os.fork()==0: time.sleep(5); os._exit(0)\n    n+=1\nexcept BlockingIOError: pass\nprint(n)")
    assert 0 < int(s.cikti.strip()) < 64


def test_sure_siniri_ve_konteyner_kalmaz():
    t = time.monotonic()
    assert dene("while True: pass", sure=3).kod is None
    assert time.monotonic() - t < 15
    kalan = subprocess.run(["docker", "ps", "-aq", "--filter", "name=^kanit-"], capture_output=True, text=True).stdout
    assert kalan.strip() == ""


def test_cikti_siniri():
    s = dene("import sys\nfor _ in range(2000): sys.stdout.write('x'*10000)")
    assert s.kesildi and len(s.cikti) == CIKTI_SINIRI


def test_bizim_ortam_degiskenlerimiz_gecmez(monkeypatch):
    monkeypatch.setitem(os.environ, "GEMINI_API_KEY", "sahte-sir-123")
    assert "sahte-sir-123" not in dene("import os;print(dict(os.environ))").cikti


def test_docker_soketi_ve_ev_klasoru_yok():
    s = dene(f"import os;print([p for p in ('/var/run/docker.sock','/run/docker.sock',{HOME!r},'/media','/host_mnt') if os.path.exists(p) and (p!='/media' or os.listdir(p))])")
    assert s.cikti.strip() == "[]"


def test_calismalar_arasi_iz_kalmaz():
    dene("open('/tmp/iz','w').write('x')")
    assert dene("import os;print(os.path.exists('/tmp/iz'))").cikti.strip() == "False"


def test_olmayan_imaj_altyapi_hatasidir():
    from kanit.sandbox import SandboxHatasi
    with pytest.raises(SandboxHatasi):
        calistir("kanit-yok-boyle:imaj", "print(1)")
