import csv, io, os, shutil, subprocess, sys, time
exe = os.path.join(os.path.dirname(sys.executable), "Gioco.exe"); shutil.copy(sys.executable, exe)
base = ["--no_console_stats", "--session_name", "P", "--stop_existing_session", "--output_stdout", "--timed", "9", "--terminate_after_timed"]
no = ["--no_track_input", "--no_track_gpu", "--no_track_display"]
for d in ("direct3d11", "direct3d"):
    for nome, extra in (("senza display", no), ("con display", []), ("v1", ["--v1_metrics"] + no)):
        g = subprocess.Popen([exe, "prova/gioco.py", d], stdout=subprocess.DEVNULL); time.sleep(3)
        o = subprocess.run(["pc/PresentMon.exe", "--process_id", str(g.pid), *base, *extra], capture_output=True, text=True).stdout; L = o.splitlines(); print("GREZZE", len(L), *L[:1], *L[150:156], sep="\n   ")
        r = list(csv.DictReader(io.StringIO(o))); g.kill()
        k = [c for c in (r[0] if r else {}) if c and c.startswith(("TimeIn", "CPUStartTime", "msBetweenPresents", "MsBetweenPresents", "SwapChain", "PresentFlags", "PresentRuntime", "FrameType", "PresentMode", "Dropped"))]
        t = [float(x.get("TimeInMs") or x.get("CPUStartTime") or 0) for x in r]
        print("==", d, nome, "righe", len(r), "da", t[:1], "a", t[-1:], "fps", round((len(t) - 1) * 1000 / (t[-1] - t[0]), 1) if len(t) > 2 else None)
        print("  ", k)
        for x in r[150:158]: print("  ", [x[c][:14] for c in k])
