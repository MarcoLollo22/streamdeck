import os, shutil, subprocess, sys, time
sys.path.insert(0, "pc")
import controlla_fps, fps
exe = os.path.join(os.path.dirname(sys.executable), "Gioco.exe"); shutil.copy(sys.executable, exe)
for d in ("direct3d", "opengl", "direct3d11", "direct3d12"):
    g = subprocess.Popen([exe, "prova/gioco.py", d], stdout=subprocess.DEVNULL); time.sleep(3); f = fps.Fps(); f.segui(g.pid); v = []
    for _ in range(11): time.sleep(1); v.append(f.valore())
    print(d, v, f.errore, flush=True); g.kill(); f.segui(0); time.sleep(1)
g = subprocess.Popen([exe, "prova/gioco.py", "direct3d"], stdout=subprocess.DEVNULL); time.sleep(4)
p = controlla_fps.main(13, ["gioco.exe"]); print(p.riga()); g.kill()
