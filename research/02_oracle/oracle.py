"""Local operation oracle. CLI is offline; one model attempt per callback."""
import argparse, copy, hashlib, json, random, re, shlex, subprocess, time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CANDIDATES = HERE.parent / "01_benefit_analysis/candidates.json"
ENV = dict(PAGER="cat", MANPAGER="cat", LESS="-R", PIP_PROGRESS_BAR="off",
           TQDM_DISABLE="1", BASH_ENV="/root/.bashrc")
TOOL = {"type":"function", "function":{"name":"bash","description":"Run a Bash command in /testbed.",
        "parameters":{"type":"object","properties":{"command":{"type":"string"}},"required":["command"]}}}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2))


def docker(*args, **kw):
    return subprocess.run(["docker", *args], stdout=subprocess.PIPE, check=True,
                          timeout=120, **kw).stdout.decode().strip()


@contextmanager
def sandbox(image):
    cid = docker("run", "--pull=never", "-d", "--network=none", "--hostname=oracle",
                 "--cpus=2", "--memory=4g", "--pids-limit=512", "-w", "/testbed",
                 "--entrypoint=sleep", image, "1800")
    try:
        info = json.loads(docker("inspect", cid))[0]
        check(info["Image"] == image and not info["Mounts"] and
              info["HostConfig"]["NetworkMode"] == "none", "container drift")
        yield cid
    finally:
        docker("rm", "-f", cid)


def execute(cid, cmd, timeout, script=None):
    argv = ["docker", "exec", "-i"]
    for k, v in ENV.items():
        argv.extend(["-e", k+"="+v])
    args = ["-c", cmd]
    if script is not None:
        args = ["-s", "--", *shlex.split(cmd)[1:]]
    p = subprocess.run(argv+[cid, "bash", *args], input=script or b"",
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    return p.returncode, p.stdout.decode(errors="replace")


def command(call):
    f = call["function"]
    check(f["name"] == "bash", "unsupported tool")
    return json.loads(f["arguments"])["command"]


def prefix(case):
    trace = json.loads((ROOT/case["trajectory"]).read_text())
    env = trace["info"]["config"]["environment"]
    check(env["reuse_enabled"] is False and env["env"] == ENV and not env["forward_env"]
          and env["cwd"] == "/testbed" and env["interpreter"] == ["bash","-c"], "source environment")
    messages, actions, pending = [], [], []
    n = 0
    for m in trace["messages"]:
        role = m["role"]
        if role == "assistant":
            check(not pending, "missing observation")
            n += 1
            if n == case["before"]:
                break
            pending = [(x["id"], command(x)) for x in m["tool_calls"]]
        elif role == "tool":
            key, cmd = pending.pop(0)
            check(key == m["tool_call_id"], "tool order")
            e = m["extra"]
            actions.append((cmd, e["returncode"], e["raw_output"]))
        else:
            check(role == ("system" if not messages else "user") and len(messages)<2, "extra prompt")
        messages.append({k:m[k] for k in ("role","content","tool_calls","tool_call_id") if k in m})
    else:
        raise ValueError("no such assistant request")
    check([x[0] for x in actions] == case["prefix"], "review prefix commands first")
    check(not re.search(r'Available reuse candidates|oracle-run|reuse_run', str(messages)), "reuse leak")
    return messages, actions


def fingerprint(cid):
    rc, out = execute(cid, "set -e; git rev-parse HEAD; git status --porcelain; git diff HEAD --binary | sha256sum; python -V; which python; env | sort | sha256sum", 30)
    check(rc == 0, out)
    return out


@contextmanager
def checkpoint(case, actions):
    with sandbox(case["image"]) as cid:
        check(fingerprint(cid).splitlines()[0] == case["head"], "base mismatch")
        for cmd, rc, raw in actions:
            check(execute(cid, cmd, 60) == (rc, raw), "replay diverged: "+cmd)
        state = fingerprint(cid)
        image = docker("commit", cid)
    try:
        yield image, state
    finally:
        docker("image", "rm", image)


def prompts(history, c):
    a = c["goal"]
    b = a+"\n"+c["guide"]
    d = b+"\nOptional standalone Bash tool: oracle-run "+c["arguments"]
    return {k:history+[dict(role="user", content=p)] for k,p in zip("ABC",(a,b,d))}


def mock(commands):
    stream = iter(commands)
    def request(payload, timeout):
        cmd = next(stream, None)
        calls = [] if not cmd else [dict(id="call_"+str(len(payload["messages"])), type="function",
            function=dict(name="bash", arguments=json.dumps({"command":cmd})))]
        return dict(message=dict(role="assistant", content="", tool_calls=calls))
    return request


def branch(cid, history, cfg, patterns, script, request):
    messages = copy.deepcopy(history)
    events, evidence = [], {}
    status = "budget"
    start = time.monotonic()
    deadline = start+cfg["seconds"]
    for _ in range(cfg["requests"]):
        if time.monotonic() >= deadline:
            break
        event = dict(utc=datetime.now(timezone.utc).isoformat(), tools=[])
        events.append(event)
        then = time.monotonic()
        try:
            reply = request(dict(model=cfg["model"], temperature=cfg["temperature"],
                max_tokens=cfg["max_tokens"], messages=messages, tools=[TOOL]),
                min(cfg["request_timeout"], deadline-then))
            event.update(reply)
        except (TimeoutError, ConnectionError) as err:
            event["error"] = type(err).__name__
            continue
        finally:
            event["request_s"] = time.monotonic()-then
        msg = reply["message"]
        if time.monotonic() >= deadline:
            break
        if not msg.get("tool_calls"):
            status = "gave_up"
            break
        messages.append(msg)
        for call in msg["tool_calls"]:
            if time.monotonic() >= deadline:
                break
            t = time.monotonic()
            item = dict(script=False)
            event["tools"].append(item)
            try:
                cmd = command(call)
                item["command"] = cmd
                direct = script is not None and re.match(r"^oracle-run(?:\s|$)", cmd.strip())
                if direct:
                    shlex.split(cmd)
                    item["script"] = True
                rc, out = execute(cid, cmd, min(cfg["tool_timeout"], deadline-t),
                                  script if direct else None)
            except (ValueError, KeyError, TypeError) as err:
                rc, out = 2, "Invalid tool call: "+type(err).__name__
            except subprocess.TimeoutExpired:
                rc, out, status = 124, "Tool timeout", "timeout"
            item.update(rc=rc, output=out, seconds=time.monotonic()-t, bytes=len(out.encode()))
            messages.append(dict(role="tool", tool_call_id=call["id"],
                content=f"<returncode>{rc}</returncode>\n<output>\n{out}</output>"))
            if status == "timeout" or time.monotonic() >= deadline:
                break
            if rc in (0,1):
                for p in patterns:
                    if hit := re.search(p, out, re.M):
                        evidence[p] = hit[0]
            if len(evidence) == len(patterns):
                status = "complete"
                break
        if status != "budget":
            break
    elapsed = time.monotonic()-start
    def total(name):
        values = [(e.get("usage") or {}).get(name) for e in events]
        return sum(values) if values and None not in values else None
    pin, pout = total("prompt_tokens"), total("completion_tokens")
    tools = [x for e in events for x in e["tools"]]
    return dict(status=status, evidence=evidence, elapsed_s=elapsed, requests=len(events),
                input_tokens=pin, output_tokens=pout, cached=total("prompt_cache_hit_tokens"),
                tokens=None if None in (pin,pout) else pin+pout, tool_count=len(tools),
                tool_s=sum(x["seconds"] for x in tools), script_calls=sum(x["script"] for x in tools),
                request_s=sum(e["request_s"] for e in events), events=events)


def run(case, cfg, output, provider=None):
    output.mkdir(parents=True)
    history, actions = prefix(case)
    patterns = case["evidence"]
    check(patterns and len(set(patterns)) == len(patterns) and
          all(not re.compile(p).search("") for p in patterns), "invalid rubric")
    script = (HERE/case["script"]).read_bytes()
    check(script and case["guide"] and case["arguments"], "missing treatment")
    arms = prompts(history, case)
    order = list(arms)
    random.Random(str(cfg["seed"])+case["id"]).shuffle(order)
    mode = "mock" if provider is None else "local-operation"
    save(output/"plan.json", dict(case=case, settings=cfg, order=order, mode=mode,
        script_sha=sha(script), code_sha=sha(Path(__file__).read_bytes()), network="none", tool=TOOL))
    with checkpoint(case, actions) as (image, state):
        for arm in order:
            with sandbox(image) as cid:
                check(fingerprint(cid) == state, "clone mismatch")
                request = mock(case["mock"][arm]) if provider is None else provider
                data = branch(cid, arms[arm], cfg, patterns, script if arm=="C" else None, request)
                save(output/(arm+".json"), dict(arm=arm, image=image, state=state,
                    initial=arms[arm], **data))
                print(arm, data["status"], data["script_calls"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", type=Path, default=HERE/"smoke.json")
    parser.add_argument("--out", default="runs/"+datetime.now().strftime("%Y%m%d-%H%M%S"))
    parser.add_argument("--candidates", action="store_true")
    args = parser.parse_args()
    if args.candidates:
        rows = json.loads(CANDIDATES.read_text())
        print(list(rows)[:10] if isinstance(rows,dict) else (len(rows),list(rows[0]) if rows else []))
    else:
        dest = (HERE/args.out).resolve()
        check(dest.is_relative_to(HERE), "outside workspace")
        run(json.loads(args.case.read_text()), json.loads((HERE/"settings.json").read_text()), dest)
