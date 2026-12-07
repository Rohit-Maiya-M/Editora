"""Run state and job log. Local JSON files only.
Each stage records: ran (did it execute), verdict (what we can honestly say about the result) and detail."""
import json, os, time

class Run:
    def __init__(self, out_dir):
        self.dir = out_dir; os.makedirs(out_dir, exist_ok=True)
        self.log_path = os.path.join(out_dir, "joblog.jsonl")
        self.state_path = os.path.join(out_dir, "state.json")
        if os.path.exists(self.state_path):
            with open(self.state_path) as f: self.state = json.load(f)
        else:
            self.state = {"stages": {}, "submitted": False, "blocking": [], "notes": []}
    def log(self, stage, event, **kw):
        rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "stage": stage, "event": event, **kw}
        with open(self.log_path, "a") as f: f.write(json.dumps(rec) + "\n")
        return rec
    def set(self, stage, status, verdict=None, detail=None, **kw):
        self.state["stages"][stage] = {"status": status, "verdict": verdict or status, "detail": detail or "", **kw}; self.save()
    def verdict(self, stage, verdict, detail=""):
        st = self.state["stages"].setdefault(stage, {"status": "ok"}); st["verdict"] = verdict; st["detail"] = detail; self.save()
    def block(self, msg):
        if msg not in self.state["blocking"]: self.state["blocking"].append(msg); self.save()
    def stage_log(self, stage):
        if not os.path.exists(self.log_path): return []
        with open(self.log_path) as f:
            return [json.loads(l) for l in f if f'"stage": "{stage}"' in l]
    def save(self):
        with open(self.state_path, "w") as f: json.dump(self.state, f, indent=1)
