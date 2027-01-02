"""Free local trial on a private Ollama server, so the shared one is left alone.

Start it through run_local_trial.sh, which holds the machine-wide GPU lock.
Takes the same arguments as ripple.evaluate.
"""
import os
import shutil
import subprocess
import sys
import time
import urllib.request

PORT, PARALLEL = 11500, 4
CTX = int(os.environ.get("RIPPLE_CTX", 8192))


def main():
    url = f"http://127.0.0.1:{PORT}"
    env = dict(os.environ, OLLAMA_HOST=f"127.0.0.1:{PORT}", OLLAMA_NUM_PARALLEL=str(PARALLEL),
               OLLAMA_CONTEXT_LENGTH=str(CTX), OLLAMA_MAX_LOADED_MODELS="1", OLLAMA_NOPRUNE="1")
    with open("runs/ollama.log", "w") as log:
        server = subprocess.Popen([shutil.which("ollama"), "serve"], env=env, stdout=log, stderr=log)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(url + "/api/version", timeout=2)
                break
            except OSError:
                if server.poll() is not None:
                    raise SystemExit("the private Ollama server did not start; see runs/ollama.log")
                time.sleep(0.5)
        else:
            raise SystemExit("the private Ollama server is not answering")
        os.environ["OLLAMA_URL"] = url
        from .evaluate import main as evaluate
        evaluate(["--backend", "ollama", "--workers", str(PARALLEL), *sys.argv[1:]])
    finally:
        # Only this server and the model process it started.
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(server.pid)], capture_output=True)
        else:
            server.terminate()


if __name__ == "__main__":
    main()
