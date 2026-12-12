import json
import os
import signal
import ssl
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen

os.chdir("/opt/autoqa")
context = ssl.create_default_context(cafile="tls.crt")
auth = "Bearer " + open("token").read().strip()
url = "https://" + open("host").read().strip() + ":8443/"


def post(path, data):
    request = Request(url + path, json.dumps(data).encode(), {"Authorization": auth})
    with urlopen(request, context=context, timeout=15) as response:
        return json.load(response)


def run(case):
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(["bash", "run-case.sh", case], stdout=log,
                                stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = proc.wait(timeout=900)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            code = 124
        log.seek(max(0, log.tell() - 32768))
        return code, log.read().decode("utf-8", errors="replace")


result = None
while True:
    try:
        if result:
            post("result", result)
            result = None
        task = post("claim", {})
        if not task:
            time.sleep(4)
            continue
        print("Running", task["case"], flush=True)
        code, output = run(task["case"])
        result = dict(task, code=code, output=output)
    except (OSError, ValueError) as exc:
        print(exc, flush=True)
        time.sleep(5)
