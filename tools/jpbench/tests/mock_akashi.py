"""Stand-in for the Akashi binary (protocol test only): random walks that ignore fuel, so the driver's
VN repair path gets exercised. Usage: mock_akashi.py <seed>"""
import json
import random
import sys

rng = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
EVEN = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (0, -1)]
ODD = [(-1, -1), (-1, 0), (0, 1), (1, 0), (1, -1), (0, -1)]
problem = None
for line in sys.stdin:
    req = json.loads(line)
    if req["phase"] == "select":
        problem = req["problem"]
        n = len(problem["agents"])
        ans = [0] * (n - 1) + [1]
    else:
        m = problem["map"]
        H, W, cells = m["height"], m["width"], m["cells"]
        status = {t["pos"]: t["status"] for t in req["state"]["traffics"]}
        S = req["steps"]
        ans = []
        for ag in req["state"]["agents"]:
            pos, t, acts = ag["pos"], 0, []
            while True:
                r, c = divmod(pos, W)
                opts = []
                for d, (dr, dc) in enumerate(EVEN if r % 2 == 0 else ODD):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < H and 0 <= cc < W and cells[rr][cc] != 3:
                        opts.append((d, rr * W + cc))
                terr = cells[r][c]
                dt = 2 if terr == 0 else 3 if terr == 2 else (1, 2, 4)[status.get(pos, 0)]
                if not opts or t + dt > S:
                    break
                d, pos = rng.choice(opts)
                acts.append(d)
                t += dt
            if t < S:
                acts.append(-(S - t))
            ans.append(acts)
    print(json.dumps({"requestId": req["requestId"], "answer": ans}), flush=True)
