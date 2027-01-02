import os, shutil, subprocess, sys, time
sys.path.insert(0, "pc")
import controlla_fps, fps, guida
exe = os.path.join(os.path.dirname(sys.executable), "Gioco.exe")
if not os.path.exists(exe): shutil.copy(sys.executable, exe)
g = subprocess.Popen([exe, "prova/gioco.py", "direct3d11"]); time.sleep(4)
if sys.argv[1] == "gioco":
    p = controlla_fps.main(12, ["gioco.exe"]); g.kill(); time.sleep(3); p.leggi(); print("dopo la chiusura:", repr(p.gioco), p.fps, "presentmon finito", p.contatore.processo is None or p.contatore.processo.poll() is not None)
else:
    print("permesso", guida.permesso_fps()); f = fps.Fps(); f.segui(g.pid); v = []
    for _ in range(12): time.sleep(1); v.append(f.valore())
    print("fps", v, f.errore); g.kill()
