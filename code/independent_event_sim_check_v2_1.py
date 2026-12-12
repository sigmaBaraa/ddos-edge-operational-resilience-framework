"""
Independent Reference Verification: Discrete-Time Event Simulator (dt = 0.1 s)
cross-checking all closed-form single-node and multi-node water-filling equations
in verify_capacity_v2_1.py.

Steps time explicitly with bounded-capacity clamping, overflow accounting,
power/boot masks, synchronization pause T_sync, and both uncapped and
per-site-capped multi-node collector water-filling.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Optional, Sequence

from verify_capacity_v2_1 import (
    KIB,
    MIB,
    allocate_water_filling_rates,
    compute_active_overlap_duration,
    evaluate_outage_and_drain,
    water_filling_multinode_drain,
)


def simulate_single_node(
    Q, Q_h, eta, B0, s,
    wan_duration, unpowered_ivs, boot_ivs, r_out,
    T_sync, r_sync, r_drain, c_delivery,
    dt=0.1, max_sim_s=50000.0
):
    C_pay = (Q - Q_h) / (1.0 + eta)
    q = float(B0)
    ovf_out = 0.0
    ovf_sync = 0.0

    def is_blocked(t):
        for a, b in list(unpowered_ivs) + list(boot_ivs):
            if a <= t < b:
                return True
        return False

    n1 = int(round(wan_duration / dt))
    for step in range(n1):
        t = step * dt
        if not is_blocked(t):
            add = r_out * s * dt
            if q + add > C_pay:
                ovf_out += (q + add) - C_pay
                q = C_pay
            else:
                q += add
    B_reconn = q

    n2 = int(round(T_sync / dt))
    for _ in range(n2):
        add = r_sync * s * dt
        if q + add > C_pay:
            ovf_sync += (q + add) - C_pay
            q = C_pay
        else:
            q += add
    B_after_sync = q

    if q == 0.0 and c_delivery >= r_drain * s:
        return B_reconn, ovf_out, B_after_sync, ovf_sync, 0.0, T_sync
    if c_delivery <= r_drain * s:
        return B_reconn, ovf_out, B_after_sync, ovf_sync, math.inf, math.inf

    t_d = 0.0
    while q > 0.0 and t_d < max_sim_s:
        q += (r_drain * s - c_delivery) * dt
        t_d += dt
        if q <= 0.0:
            t_d += q / (c_delivery - r_drain * s)
            q = 0.0
            break
    return B_reconn, ovf_out, B_after_sync, ovf_sync, t_d, T_sync + t_d


def simulate_multinode_waterfill(
    backlogs: Sequence[float],
    ongoing_rates: Sequence[float],
    C_total: float,
    site_caps: Optional[Sequence[float]] = None,
    dt: float = 0.1,
    max_s: float = 20000.0,
):
    K = len(backlogs)
    q = list(map(float, backlogs))
    done = [0.0 if b == 0 else None for b in q]
    t = 0.0
    while any(d is None for d in done) and t < max_s:
        active = [i for i in range(K) if done[i] is None]
        net_rates = allocate_water_filling_rates(active, ongoing_rates, C_total, site_caps=site_caps)
        if any(net_rates[i] <= 0 for i in active):
            return [math.inf] * K
        t += dt
        for i in active:
            q[i] -= net_rates[i] * dt
            if q[i] <= 0.0:
                done[i] = t + q[i] / net_rates[i]
                q[i] = 0.0
    return done


if __name__ == "__main__":
    Q, Q_h, eta, B0, r, s = 64 * MIB, 4 * MIB, 0.25, 2 * MIB, 10.0, 512.0
    scenarios = [
        ("S_1h_64KiBs", dict(B0=B0, wan_duration=3600, unpowered_ivs=[], boot_ivs=[], r_out=10, T_sync=0, r_sync=10, r_drain=10, c_delivery=64*KIB)),
        ("S_1h_16KiBs", dict(B0=B0, wan_duration=3600, unpowered_ivs=[], boot_ivs=[], r_out=10, T_sync=0, r_sync=10, r_drain=10, c_delivery=16*KIB)),
        ("S_compound_38m_sync120", dict(B0=B0, wan_duration=3600, unpowered_ivs=[(-600,-300),(1200,2400)], boot_ivs=[(2400,2520)], r_out=10, T_sync=120, r_sync=10, r_drain=10, c_delivery=64*KIB)),
        ("S_zeroB0_sync120_regression", dict(B0=0, wan_duration=0, unpowered_ivs=[], boot_ivs=[], r_out=0, T_sync=120, r_sync=10, r_drain=10, c_delivery=64*KIB)),
        ("S_sync_overflow_regression", dict(B0=47.5*MIB, wan_duration=0, unpowered_ivs=[], boot_ivs=[], r_out=0, T_sync=300, r_sync=10, r_drain=10, c_delivery=64*KIB)),
        ("S_outage_overflow_4h", dict(B0=B0, wan_duration=14400, unpowered_ivs=[], boot_ivs=[], r_out=10, T_sync=60, r_sync=10, r_drain=5, c_delivery=64*KIB)),
        ("S_128kbps_eff", dict(B0=B0, wan_duration=3600, unpowered_ivs=[], boot_ivs=[], r_out=10, T_sync=0, r_sync=10, r_drain=10, c_delivery=0.128e6/8*0.70)),
    ]

    report = []
    for name, kw in scenarios:
        H_act = compute_active_overlap_duration((0, kw["wan_duration"]), kw["unpowered_ivs"], kw["boot_ivs"])
        ana = evaluate_outage_and_drain(
            Q, Q_h, eta, kw["B0"], kw["r_out"], s, H_act,
            kw["T_sync"], kw["r_sync"], kw["r_drain"], kw["c_delivery"]
        )
        sim = simulate_single_node(Q, Q_h, eta, s=s, **kw)
        b_err = abs(ana.B_reconn_bytes - sim[0])
        bs_err = abs(ana.B_sync_retained_bytes - sim[2])
        ov_err = abs((ana.overflow_outage_bytes + ana.overflow_sync_bytes) - (sim[1] + sim[3]))
        t_err = 0.0 if (math.isinf(ana.total_recovery_seconds) and math.isinf(sim[5])) else abs(ana.total_recovery_seconds - sim[5])
        assert b_err < 1.0 and bs_err < 1.0 and ov_err < 1.0 and t_err < 0.25, f"Mismatch in {name}: {b_err}, {bs_err}, {ov_err}, {t_err}"
        report.append({
            "scenario": name,
            "ana_B_reconn_MiB": round(ana.B_reconn_bytes / MIB, 4),
            "sim_B_reconn_MiB": round(sim[0] / MIB, 4),
            "ana_total_rec_s": round(ana.total_recovery_seconds, 2),
            "sim_total_rec_s": round(sim[5], 2),
            "max_time_diff_s": round(t_err, 5),
            "match": True,
        })

    # Uncapped 4-node water-filling cross-check
    wf_ana, ok = water_filling_multinode_drain([5*MIB, 10*MIB, 15*MIB, 20*MIB], [5120.0]*4, 64*KIB)
    wf_sim = simulate_multinode_waterfill([5*MIB, 10*MIB, 15*MIB, 20*MIB], [5120.0]*4, 64*KIB)
    wf_max_err = max(abs(a - b) for a, b in zip(wf_ana, wf_sim))
    assert ok and wf_max_err < 0.25, f"Uncapped water-filling mismatch: {wf_max_err}"

    # Capped 4-node water-filling cross-check (u_4 = 10 KiB/s -> 4,096.0 s)
    caps = [math.inf, math.inf, math.inf, 10*KIB]
    wf_cap_ana, cap_ok = water_filling_multinode_drain([5*MIB, 10*MIB, 15*MIB, 20*MIB], [5120.0]*4, 64*KIB, site_caps=caps)
    wf_cap_sim = simulate_multinode_waterfill([5*MIB, 10*MIB, 15*MIB, 20*MIB], [5120.0]*4, 64*KIB, site_caps=caps)
    wf_cap_err = max(abs(a - b) for a, b in zip(wf_cap_ana, wf_cap_sim))
    assert cap_ok and math.isclose(wf_cap_ana[3], 4096.0, rel_tol=1e-9) and wf_cap_err < 0.25, f"Capped water-filling mismatch: {wf_cap_err}"

    out = {
        "single_node_crosschecks": report,
        "multinode_uncapped_ana_s": [round(x, 2) for x in wf_ana],
        "multinode_uncapped_sim_s": [round(x, 2) for x in wf_sim],
        "multinode_uncapped_max_err_s": round(wf_max_err, 5),
        "multinode_capped_site4_10KiBs_ana_s": [round(x, 2) for x in wf_cap_ana],
        "multinode_capped_site4_10KiBs_sim_s": [round(x, 2) for x in wf_cap_sim],
        "multinode_capped_max_err_s": round(wf_cap_err, 5),
        "all_crosschecks_passed": True,
    }
    out_path = Path(__file__).resolve().parent.parent / "outputs" / "independent_event_sim_output_v2_1.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))
    print(f"\nINDEPENDENT V2.1 EVENT-SIMULATOR CROSS-CHECK PASSED -> {out_path}")
