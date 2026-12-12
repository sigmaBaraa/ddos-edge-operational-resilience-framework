"""
V2.1 Analytical Capacity, Compound-Outage, Synchronization, Flash-Write Sensitivity,
Availability, and Cohort-Reconciliation Verification Suite.

All numerical examples are illustrative analytical assumptions, not empirical detector
or Yemeni field measurements.

Verifies every mathematical equation, boundary case, and worked example in Manuscript V2.1:
  1. Consistent binary (KiB/MiB) vs decimal (KB/MB/Mbps) unit arithmetic.
  2. Base-rate false-positive storage load:
     - 8.82% FPR @ 1,000 benign flows/s -> 162.57 MB/h (155.04 MiB/h; 2.42x gross 64 MiB;
       3.23x usable 48.00 MiB; fills usable quota from empty in 18.6 min).
     - 0.058% low FPR -> 0.58 alerts/s -> fills usable 48 MiB quota in 47.08 h (~47.1 h).
  3. Temporal-overlap compound-outage active-time accounting H_act (Eqs. 1-2).
  4. Bounded backlog accumulation and explicit overflow accounting during T_sync (Eqs. 3-4).
  5. Zero-initial-backlog + nonzero T_sync regression behavior.
  6. Exhaustive throughput regime classification (drain vs infinite stalling/growth).
  7. Multi-node static equal-share, uncapped water-filling, AND per-site link-capped
     water-filling drain (Eq. 5; node-4 capped at u_4 = 10 KiB/s -> 4,096.0 s).
  8. Logical payload (442.37 MB/day), framed logical log (552.96 MB/day @ h = 128 B),
     filesystem-aligned (3.539 vs 0.708 GB/day), and physical NAND flash write sensitivity
     across alpha_j in {1, 2} and WAF = 5 (Eq. 6).
  9. Operational availability (V_j <= E_j = P_j * O_j, Eqs. 7-8) and complete cohort
     reconciliation including N = 0 and V2.1 Section 5.2 worked cohort (88 / 95 = 92.6%).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
import sympy as sp

KIB = 1024
MIB = 1024 ** 2
KB_DEC = 1000
MB_DEC = 1000 ** 2
GB_DEC = 1000 ** 3


def usable_payload_capacity(Q: float, Q_h: float, eta: float) -> float:
    """Usable ordinary alert payload capacity C_payload in bytes."""
    if Q < 0 or Q_h < 0 or Q_h > Q:
        raise ValueError(f"Invalid quota bounds: require 0 <= Q_h ({Q_h}) <= Q ({Q})")
    if eta < 0:
        raise ValueError(f"Invalid overhead factor: require eta >= 0, got {eta}")
    return (Q - Q_h) / (1.0 + eta)


def required_disk_allocation(B0: float, r: float, s: float, H_act: float, eta: float, Q_h: float) -> float:
    """Eq. (1): Deterministic gross disk allocation S_i (bytes)."""
    if min(B0, r, s, H_act, eta, Q_h) < 0:
        raise ValueError("All parameters must be non-negative")
    return (1.0 + eta) * (B0 + r * s * H_act) + Q_h


def max_active_outage_duration(Q: float, Q_h: float, B0: float, r: float, s: float, eta: float) -> float:
    """Eq. (2): Maximum powered-observable disconnected duration H_max (s)."""
    if B0 < 0 or r < 0 or s < 0:
        raise ValueError("B0, r, s must be non-negative")
    C_pay = usable_payload_capacity(Q, Q_h, eta)
    remaining = C_pay - B0
    if remaining <= 0:
        return 0.0
    if r * s == 0:
        return math.inf
    return remaining / (r * s)


def compute_active_overlap_duration(
    wan_interval: Tuple[float, float],
    unpowered_intervals: Sequence[Tuple[float, float]],
    boot_recovery_intervals: Sequence[Tuple[float, float]] = (),
    unobservable_intervals: Sequence[Tuple[float, float]] = (),
) -> float:
    """Compute exact temporal measure H_act = |T_WAN \\ (T_down U T_boot U T_unobs)|."""
    w0, w1 = wan_interval
    if w1 < w0:
        raise ValueError("Invalid WAN interval: end < start")
    if w1 == w0:
        return 0.0
    blocked: List[Tuple[float, float]] = []
    for iv_list in (unpowered_intervals, boot_recovery_intervals, unobservable_intervals):
        for a, b in iv_list:
            if b < a:
                raise ValueError(f"Invalid blocked interval ({a}, {b})")
            ca, cb = max(w0, a), min(w1, b)
            if cb > ca:
                blocked.append((ca, cb))
    if not blocked:
        return w1 - w0
    blocked.sort()
    merged: List[Tuple[float, float]] = [blocked[0]]
    for a, b in blocked[1:]:
        la, lb = merged[-1]
        if a <= lb:
            merged[-1] = (la, max(lb, b))
        else:
            merged.append((a, b))
    blocked_len = sum(b - a for a, b in merged)
    return max(0.0, (w1 - w0) - blocked_len)


@dataclass
class OutageAndDrainResult:
    C_payload_bytes: float
    C_payload_discrete_records: int
    C_payload_discrete_bytes: float
    queue_policy: str
    B_out_demand_bytes: float
    B_reconn_bytes: float
    overflow_outage_bytes: float
    overflow_outage_records: float
    rejected_new_outage_bytes: float
    evicted_retained_outage_bytes: float
    B_sync_demand_bytes: float
    B_sync_retained_bytes: float
    overflow_sync_bytes: float
    overflow_sync_records: float
    rejected_new_sync_bytes: float
    evicted_retained_sync_bytes: float
    backlog_drain_seconds: float
    total_recovery_seconds: float
    steady_state_sustainable: bool
    time_to_post_sync_saturation_seconds: Optional[float]
    regime: str


def _split_overflow_by_policy(
    prev_retained: float,
    new_arrivals: float,
    cap: float,
    policy: str,
) -> Tuple[float, float, float]:
    """Return (retained_after, rejected_new_bytes, evicted_retained_bytes)."""
    if policy not in ("tail_drop", "head_drop"):
        raise ValueError(f"Unsupported queue_policy '{policy}'; use 'tail_drop' or 'head_drop'")
    demand = prev_retained + new_arrivals
    if demand <= cap:
        return demand, 0.0, 0.0
    overflow = demand - cap
    if policy == "tail_drop":
        return cap, overflow, 0.0
    evicted_prev = min(prev_retained, overflow)
    rejected_new = max(0.0, overflow - evicted_prev)
    return cap, rejected_new, evicted_prev


def evaluate_outage_and_drain(
    Q: float,
    Q_h: float,
    eta: float,
    B0: float,
    r_out: float,
    s: float,
    H_act: float,
    T_sync: float,
    r_sync: float,
    r_drain: float,
    c_delivery: float,
    queue_policy: str = "head_drop",
    discrete_records: bool = False,
    allow_pre_overflow_B0: bool = False,
) -> OutageAndDrainResult:
    """Unified bounded-storage outage, synchronization-pause, and drain evaluation (Eqs. 1-4)."""
    if min(B0, r_out, s, H_act, T_sync, r_sync, r_drain, c_delivery) < 0:
        raise ValueError("Rates, sizes, times, and backlog must be non-negative")
    C_pay = usable_payload_capacity(Q, Q_h, eta)
    n_cap_disc = int(math.floor(C_pay / s)) if s > 0 else 0
    C_pay_disc = n_cap_disc * s if s > 0 else C_pay
    eff_cap = C_pay_disc if discrete_records else C_pay

    if B0 > eff_cap and not allow_pre_overflow_B0:
        raise ValueError(f"Initial payload backlog B0 ({B0}) exceeds usable capacity ({eff_cap})")

    init_b = min(B0, eff_cap)
    arr_out = (math.floor(r_out * H_act) * s) if (discrete_records and s > 0) else (r_out * s * H_act)
    B_out_demand = init_b + arr_out
    B_reconn, rej_out, evict_out = _split_overflow_by_policy(init_b, arr_out, eff_cap, queue_policy)
    O_out = rej_out + evict_out
    O_out_rec = (O_out / s) if s > 0 else 0.0

    arr_sync = (math.floor(r_sync * T_sync) * s) if (discrete_records and s > 0) else (r_sync * s * T_sync)
    B_sync_demand = B_reconn + arr_sync
    B_sync_ret, rej_sync, evict_sync = _split_overflow_by_policy(B_reconn, arr_sync, eff_cap, queue_policy)
    O_sync = rej_sync + evict_sync
    O_sync_rec = (O_sync / s) if s > 0 else 0.0

    gen_rate = r_drain * s
    if B_sync_ret == 0.0:
        if c_delivery >= gen_rate:
            drain_t = 0.0
            total_t = T_sync
            sust = True
            sat_t = None
            regime = "zero_backlog_sustainable"
        else:
            drain_t = math.inf
            total_t = math.inf
            sust = False
            sat_t = eff_cap / (gen_rate - c_delivery)
            regime = "zero_backlog_unsustainable_growth"
    else:
        if c_delivery > gen_rate:
            drain_t = B_sync_ret / (c_delivery - gen_rate)
            total_t = T_sync + drain_t
            sust = True
            sat_t = None
            regime = "positive_backlog_finite_drain"
        elif math.isclose(c_delivery, gen_rate, rel_tol=1e-12, abs_tol=1e-12):
            drain_t = math.inf
            total_t = math.inf
            sust = False
            sat_t = None
            regime = "positive_backlog_stalled_equilibrium"
        else:
            drain_t = math.inf
            total_t = math.inf
            sust = False
            sat_t = (eff_cap - B_sync_ret) / (gen_rate - c_delivery)
            regime = "positive_backlog_unsustainable_growth"

    return OutageAndDrainResult(
        C_payload_bytes=C_pay,
        C_payload_discrete_records=n_cap_disc,
        C_payload_discrete_bytes=C_pay_disc,
        queue_policy=queue_policy,
        B_out_demand_bytes=B_out_demand,
        B_reconn_bytes=B_reconn,
        overflow_outage_bytes=O_out,
        overflow_outage_records=O_out_rec,
        rejected_new_outage_bytes=rej_out,
        evicted_retained_outage_bytes=evict_out,
        B_sync_demand_bytes=B_sync_demand,
        B_sync_retained_bytes=B_sync_ret,
        overflow_sync_bytes=O_sync,
        overflow_sync_records=O_sync_rec,
        rejected_new_sync_bytes=rej_sync,
        evicted_retained_sync_bytes=evict_sync,
        backlog_drain_seconds=drain_t,
        total_recovery_seconds=total_t,
        steady_state_sustainable=sust,
        time_to_post_sync_saturation_seconds=sat_t,
        regime=regime,
    )


def allocate_water_filling_rates(
    active_nodes: Sequence[int],
    ongoing_byte_rates: Sequence[float],
    C_total: float,
    site_caps: Optional[Sequence[float]] = None,
) -> Dict[int, float]:
    """Compute instantaneous max-min water-filling service rates s_i subject to
    ongoing_byte_rates[i] < s_i <= site_caps[i] across currently draining nodes,
    after reserving ongoing_byte_rates[j] (up to cap) for already-empty nodes.
    Returns mapping active_node_index -> net_drain_rate (s_i - ongoing_byte_rates[i])."""
    K = len(ongoing_byte_rates)
    caps = [math.inf] * K if site_caps is None else [float(x) for x in site_caps]
    active_set = set(active_nodes)
    idle_need = sum(min(ongoing_byte_rates[i], caps[i]) for i in range(K) if i not in active_set)
    base_active_need = sum(ongoing_byte_rates[i] for i in active_nodes)
    surplus = C_total - idle_need - base_active_need

    net_rates: Dict[int, float] = {i: 0.0 for i in active_nodes}
    if surplus <= 0:
        return net_rates

    unclamped = []
    for i in active_nodes:
        headroom = caps[i] - ongoing_byte_rates[i]
        if headroom <= 0:
            net_rates[i] = headroom  # cannot drain in finite time
        else:
            unclamped.append(i)

    rem_surplus = surplus
    while unclamped and rem_surplus > 0:
        share = rem_surplus / len(unclamped)
        newly_clamped = [i for i in unclamped if share >= (caps[i] - ongoing_byte_rates[i])]
        if not newly_clamped:
            for i in unclamped:
                net_rates[i] = share
            rem_surplus = 0.0
            break
        for i in newly_clamped:
            headroom = caps[i] - ongoing_byte_rates[i]
            net_rates[i] = headroom
            rem_surplus -= headroom
        unclamped = [i for i in unclamped if i not in newly_clamped]
    return net_rates


def water_filling_multinode_drain(
    backlogs: Sequence[float],
    ongoing_byte_rates: Sequence[float],
    C_total: float,
    site_caps: Optional[Sequence[float]] = None,
) -> Tuple[List[float], bool]:
    """Exact water-filling drain times when K nodes share collector ingest budget C_total
    and optional per-site uplink/service caps u_i (site_caps)."""
    K = len(backlogs)
    if K != len(ongoing_byte_rates) or K == 0:
        raise ValueError("Non-empty equal-length sequences required")
    if site_caps is not None and len(site_caps) != K:
        raise ValueError("site_caps length must match backlogs length")
    if C_total < sum(ongoing_byte_rates):
        return [math.inf] * K, False
    if math.isclose(C_total, sum(ongoing_byte_rates)) and any(b > 0 for b in backlogs):
        return [math.inf] * K, False

    rem = list(map(float, backlogs))
    rates = list(map(float, ongoing_byte_rates))
    finish = [0.0 if b == 0 else math.inf for b in rem]
    active = [i for i in range(K) if rem[i] > 0]
    t = 0.0

    while active:
        net_rates = allocate_water_filling_rates(active, rates, C_total, site_caps=site_caps)
        drainable = [i for i in active if net_rates[i] > 0]
        if not drainable:
            return finish, False
        dt = min(rem[i] / net_rates[i] for i in drainable)
        t += dt
        next_active = []
        for i in active:
            if net_rates[i] <= 0:
                finish[i] = math.inf
                continue
            rem[i] -= net_rates[i] * dt
            if rem[i] <= 1e-6:
                rem[i] = 0.0
                finish[i] = t
            else:
                next_active.append(i)
        active = next_active

    all_finite = all(not math.isinf(x) for x in finish)
    return finish, all_finite


def false_positive_storage_load(
    benign_flows_per_s: float,
    fpr: float,
    s_bytes: float,
    Q_bytes: float,
    Q_h_bytes: float,
    eta: float,
) -> Dict[str, float]:
    """Exact unit-consistent false-positive alert load calculation."""
    if not (0.0 <= fpr <= 1.0) or benign_flows_per_s < 0 or s_bytes < 0:
        raise ValueError("Invalid FPR or flow parameters")
    C_pay = usable_payload_capacity(Q_bytes, Q_h_bytes, eta)
    alert_rate = benign_flows_per_s * fpr
    bytes_per_s = alert_rate * s_bytes
    bytes_per_h = bytes_per_s * 3600.0
    return {
        "expected_fp_alerts_per_s": alert_rate,
        "bytes_per_hour": bytes_per_h,
        "MB_decimal_per_hour": bytes_per_h / MB_DEC,
        "MiB_binary_per_hour": bytes_per_h / MIB,
        "ratio_vs_gross_Q": bytes_per_h / Q_bytes if Q_bytes > 0 else math.inf,
        "ratio_vs_usable_C_payload": bytes_per_h / C_pay if C_pay > 0 else math.inf,
        "seconds_to_fill_usable_from_empty": (C_pay / bytes_per_s) if bytes_per_s > 0 else math.inf,
        "minutes_to_fill_usable_from_empty": (C_pay / bytes_per_s / 60.0) if bytes_per_s > 0 else math.inf,
        "hours_to_fill_usable_from_empty": (C_pay / bytes_per_s / 3600.0) if bytes_per_s > 0 else math.inf,
    }


def flash_write_sensitivity(
    r: float,
    s: float,
    commits_per_s: float,
    block_bytes: int = 4096,
    journal_factor: float = 1.0,
    waf_values: Sequence[float] = (2.0, 5.0, 10.0),
    h_framing: float = 0.0,
) -> Dict[str, object]:
    """Eq. (6): Distinguish logical payload MB/day, framed logical MB/day (with per-record
    framing overhead h_framing), filesystem-aligned GB/day, and physical NAND flash writes."""
    if r < 0 or s < 0 or h_framing < 0 or commits_per_s <= 0 or block_bytes <= 0 or journal_factor < 1.0:
        raise ValueError("Invalid flash write parameters")
    logical_payload_day = 86400.0 * r * s
    logical_framed_day = 86400.0 * r * (s + h_framing)
    if r * (s + h_framing) == 0:
        fs_day = 0.0
    else:
        framed_bytes_per_commit = (r * (s + h_framing)) / commits_per_s
        blocks_per_commit = math.ceil(framed_bytes_per_commit / block_bytes)
        fs_day = 86400.0 * commits_per_s * blocks_per_commit * block_bytes * journal_factor
    phys_gb = {f"WAF_{w:g}": (fs_day * w) / GB_DEC for w in waf_values}
    return {
        "logical_payload_MB_per_day": logical_payload_day / MB_DEC,
        "logical_payload_MiB_per_day": logical_payload_day / MIB,
        "logical_framed_MB_per_day": logical_framed_day / MB_DEC,
        "logical_framed_MiB_per_day": logical_framed_day / MIB,
        "fs_aligned_GB_per_day": fs_day / GB_DEC,
        "precommit_window_seconds": 1.0 / commits_per_s,
        "physical_GB_per_day_by_WAF": phys_gb,
    }


def compute_availability(
    V: Sequence[int],
    P_power: Sequence[int],
    O_vis: Sequence[int],
) -> Dict[str, Optional[float]]:
    """Eqs. (7)-(8): Separate power P_j, observability O_j, eligibility E_j = P_j * O_j, and V_j."""
    m = len(V)
    if m == 0 or len(P_power) != m or len(O_vis) != m:
        raise ValueError("V, P_power, and O_vis must be non-empty sequences of equal length")
    for seq_name, seq in (("V", V), ("P_power", P_power), ("O_vis", O_vis)):
        if any(x not in (0, 1) for x in seq):
            raise ValueError(f"{seq_name} must contain only binary indicators {{0, 1}}")
    E = [p * o for p, o in zip(P_power, O_vis)]
    for j, (v, e) in enumerate(zip(V, E)):
        if v > e:
            raise ValueError(f"Invariant V_j <= E_j violated at sample j={j}: V={v}, E={e}")
    sum_V = sum(V)
    sum_E = sum(E)
    return {
        "m": m,
        "eligible_samples": sum_E,
        "A_unconditional": sum_V / m,
        "A_conditional": (sum_V / sum_E) if sum_E > 0 else None,
        "power_uptime_fraction": sum(P_power) / m,
        "observability_fraction": sum(O_vis) / m,
    }


def reconcile_cohort(
    G: int, N: int, F: int, P0: int, U0: int,
    D: int, P: int, U: int, Lc: int,
) -> Dict[str, Optional[float]]:
    """Eq. (9): Complete non-overlapping cohort reconciliation at declared horizon."""
    vals = [G, N, F, P0, U0, D, P, U, Lc]
    if any((not isinstance(x, int)) or x < 0 for x in vals):
        raise ValueError("All cohort counts must be non-negative integers")
    if G == 0:
        raise ValueError("Generated cohort G must be positive (nonzero denominator)")
    if N + F + P0 + U0 != G:
        raise ValueError(f"Pre-commit conservation violated: {N}+{F}+{P0}+{U0} != {G}")
    if D + P + U + Lc != N:
        raise ValueError(f"Committed conservation violated: {D}+{P}+{U}+{Lc} != {N}")
    return {
        "L_pre": F / G,
        "U_pre": (P0 + U0) / G,
        "R_del": D / G,
        "L_comm": (Lc / N) if N > 0 else None,
        "U_comm": ((P + U) / N) if N > 0 else None,
        "R_del_given_comm": (D / N) if N > 0 else None,
        "conservation_pre_sum": (N + F + P0 + U0) / G,
        "conservation_comm_sum": ((D + P + U + Lc) / N) if N > 0 else None,
    }


def run_symbolic_and_unit_tests() -> Dict[str, object]:
    """Run SymPy symbolic proofs + exhaustive nominal, boundary, invalid, and V2.1 tests."""
    B0_s, r_s, s_s, H_s, eta_s, Q_s, Qh_s, B_s, c_s, rd_s, Tsync_s = sp.symbols(
        'B0 r s H eta Q Qh B c rd Tsync', positive=True, real=True
    )
    S_sym = (1 + eta_s) * (B0_s + r_s * s_s * H_s) + Qh_s
    Hmax_sym = sp.solve(sp.Eq(S_sym, Q_s), H_s)[0]
    Cpay_sym = (Q_s - Qh_s) / (1 + eta_s)
    assert sp.simplify(Hmax_sym - (Cpay_sym - B0_s) / (r_s * s_s)) == 0
    Td_sym = B_s / (c_s - rd_s * s_s)
    assert sp.simplify(c_s * Td_sym - (B_s + rd_s * s_s * Td_sym)) == 0

    Q, Q_h, B0, r, s, eta = 64 * MIB, 4 * MIB, 2 * MIB, 10.0, 512.0, 0.25
    C_pay = usable_payload_capacity(Q, Q_h, eta)
    assert C_pay == 48 * MIB

    S_1h = required_disk_allocation(B0, r, s, 3600.0, eta, Q_h)
    H_max_10 = max_active_outage_duration(Q, Q_h, B0, r, s, eta)
    H_max_10k = max_active_outage_duration(Q, Q_h, B0, 10000.0, s, eta)
    assert math.isclose(S_1h / MIB, 28.47265625, rel_tol=1e-12)
    assert math.isclose(H_max_10 / 3600.0, 2.6168888888888886, rel_tol=1e-12)
    assert math.isclose(H_max_10k, 9.4208, rel_tol=1e-12)

    res_1h_64k = evaluate_outage_and_drain(Q, Q_h, eta, B0, r, s, 3600.0, 0.0, r, r, 64 * KIB)
    res_1h_16k = evaluate_outage_and_drain(Q, Q_h, eta, B0, r, s, 3600.0, 0.0, r, r, 16 * KIB)
    assert res_1h_64k.B_reconn_bytes == 20529152
    assert math.isclose(res_1h_64k.backlog_drain_seconds, 339.79661016949154, rel_tol=1e-9)
    assert math.isclose(res_1h_16k.backlog_drain_seconds, 1822.5454545454545, rel_tol=1e-9)

    H_act_comp = compute_active_overlap_duration(
        wan_interval=(0, 3600),
        unpowered_intervals=[(-600, -300), (1200, 2400)],
        boot_recovery_intervals=[(2400, 2520)],
    )
    assert H_act_comp == 2280.0
    res_comp = evaluate_outage_and_drain(Q, Q_h, eta, B0, r, s, H_act_comp, 120.0, r, r, 64 * KIB)
    assert math.isclose(res_comp.total_recovery_seconds, 120.0 + (2 * MIB + 2400.0 * 5120.0) / (64 * KIB - 5120.0), rel_tol=1e-9)

    H_act_40m = compute_active_overlap_duration((0, 3600), [(1200, 2400)])
    assert H_act_40m == 2400.0
    res_40m = evaluate_outage_and_drain(Q, Q_h, eta, B0, r, s, H_act_40m, 0.0, r, r, 64 * KIB)
    assert math.isclose(res_40m.B_reconn_bytes / MIB, 13.71875, rel_tol=1e-9)

    # False-positive storage loads (Section 3.2: 8.82% vs 0.058%)
    fp_high = false_positive_storage_load(1000.0, 0.0882, 512.0, Q, Q_h, eta)
    assert math.isclose(fp_high["expected_fp_alerts_per_s"], 88.2, rel_tol=1e-12)
    assert math.isclose(fp_high["MB_decimal_per_hour"], 162.57024, rel_tol=1e-12)
    assert math.isclose(fp_high["MiB_binary_per_hour"], 155.0390625, rel_tol=1e-9)
    assert math.isclose(fp_high["ratio_vs_gross_Q"], 2.4224853515625, rel_tol=1e-9)
    assert math.isclose(fp_high["ratio_vs_usable_C_payload"], 3.22998046875, rel_tol=1e-9)
    assert math.isclose(fp_high["minutes_to_fill_usable_from_empty"], C_pay / (88.2 * 512.0 * 60.0), rel_tol=1e-9)

    fp_low = false_positive_storage_load(1000.0, 0.00058, 512.0, Q, Q_h, eta)
    assert math.isclose(fp_low["expected_fp_alerts_per_s"], 0.58, rel_tol=1e-12)
    assert math.isclose(fp_low["hours_to_fill_usable_from_empty"], C_pay / (0.58 * 512.0 * 3600.0), rel_tol=1e-9)
    assert math.isclose(fp_low["hours_to_fill_usable_from_empty"], 47.08, abs_tol=0.01)

    # Zero B0 + nonzero T_sync regression check
    reg_zero_b0 = evaluate_outage_and_drain(
        Q, Q_h, eta, B0=0.0, r_out=0.0, s=512.0, H_act=0.0,
        T_sync=120.0, r_sync=10.0, r_drain=10.0, c_delivery=64 * KIB
    )
    assert math.isclose(reg_zero_b0.backlog_drain_seconds, 614400.0 / (64 * KIB - 5120.0), rel_tol=1e-9)

    # Bounded backlog overflow during T_sync (head_drop vs tail_drop)
    reg_sync_ovf_head = evaluate_outage_and_drain(
        Q, Q_h, eta, B0=47.5 * MIB, r_out=0.0, s=512.0, H_act=0.0,
        T_sync=300.0, r_sync=10.0, r_drain=10.0, c_delivery=64 * KIB, queue_policy="head_drop"
    )
    reg_sync_ovf_tail = evaluate_outage_and_drain(
        Q, Q_h, eta, B0=47.5 * MIB, r_out=0.0, s=512.0, H_act=0.0,
        T_sync=300.0, r_sync=10.0, r_drain=10.0, c_delivery=64 * KIB, queue_policy="tail_drop"
    )
    expected_ovf = (47.5 * MIB + 10 * 512 * 300) - 48.0 * MIB
    assert reg_sync_ovf_head.B_sync_retained_bytes == C_pay
    assert math.isclose(reg_sync_ovf_head.evicted_retained_sync_bytes, expected_ovf, rel_tol=1e-9)
    assert math.isclose(reg_sync_ovf_tail.rejected_new_sync_bytes, expected_ovf, rel_tol=1e-9)
    reg_sync_ovf = reg_sync_ovf_head

    # Discrete whole-record checks
    disc_500 = evaluate_outage_and_drain(
        Q, Q_h, eta, B0=0.0, r_out=10.0, s=500.0, H_act=3600.0,
        T_sync=0.0, r_sync=0.0, r_drain=0.0, c_delivery=64 * KIB, discrete_records=True
    )
    assert disc_500.C_payload_discrete_records == int(math.floor((48 * MIB) / 500))

    # Throughput regimes F1..F6
    f1 = evaluate_outage_and_drain(Q, Q_h, eta, 0.0, 0.0, 512.0, 0.0, 0.0, 0.0, 20.0, 5120.0)
    assert f1.regime == "zero_backlog_unsustainable_growth" and f1.backlog_drain_seconds == math.inf
    f2 = evaluate_outage_and_drain(Q, Q_h, eta, 1 * MIB, 0.0, 512.0, 0.0, 0.0, 0.0, 10.0, 5120.0)
    assert f2.regime == "positive_backlog_stalled_equilibrium" and f2.backlog_drain_seconds == math.inf
    f3 = evaluate_outage_and_drain(Q, Q_h, eta, 1 * MIB, 0.0, 512.0, 0.0, 0.0, 0.0, 10.0, 0.0)
    assert f3.regime == "positive_backlog_unsustainable_growth" and f3.backlog_drain_seconds == math.inf
    f4 = evaluate_outage_and_drain(Q, Q_h, eta, 0.0, 0.0, 512.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    assert f4.regime == "zero_backlog_sustainable" and f4.total_recovery_seconds == 0.0
    f5 = evaluate_outage_and_drain(Q, Q_h, eta, B0, 10.0, 512.0, 3600.0, 0.0, 10.0, 1.0, 64 * KIB)
    assert math.isclose(f5.backlog_drain_seconds, 20529152.0 / (64 * KIB - 512.0), rel_tol=1e-9)
    f6_128k = evaluate_outage_and_drain(Q, Q_h, eta, B0, 10.0, 512.0, 3600.0, 0.0, 10.0, 10.0, 0.128e6 / 8.0 * 0.70)
    assert math.isclose(f6_128k.backlog_drain_seconds / 60.0, 56.275087719298245, rel_tol=1e-6)

    # Multi-node water-filling: uncapped AND V2.1 site-4 capped (u_4 = 10 KiB/s -> 4,096 s)
    wf_uncapped, wf_ok = water_filling_multinode_drain(
        backlogs=[5 * MIB, 10 * MIB, 15 * MIB, 20 * MIB],
        ongoing_byte_rates=[5120.0] * 4,
        C_total=64 * KIB,
    )
    assert wf_ok and all(
        math.isclose(a, b, rel_tol=1e-3)
        for a, b in zip(wf_uncapped, [465.4545, 814.5455, 1047.2727, 1163.6364])
    )
    static_node4 = (20 * MIB) / (16 * KIB - 5120.0)
    assert math.isclose(static_node4, 1861.8181818181818, rel_tol=1e-9)

    wf_capped, wf_cap_ok = water_filling_multinode_drain(
        backlogs=[5 * MIB, 10 * MIB, 15 * MIB, 20 * MIB],
        ongoing_byte_rates=[5120.0] * 4,
        C_total=64 * KIB,
        site_caps=[math.inf, math.inf, math.inf, 10 * KIB],
    )
    assert wf_cap_ok and math.isclose(wf_capped[3], 4096.0, rel_tol=1e-9)
    assert wf_capped[0] < wf_uncapped[0]  # surplus from capped node 4 speeds up sites 1-3!

    # Eq. (6) V2.1 flash writes with separate framing overhead h = 128 B
    fw_per_rec_a1 = flash_write_sensitivity(10.0, 512.0, commits_per_s=10.0, block_bytes=4096, journal_factor=1.0, waf_values=(5.0,), h_framing=128.0)
    fw_grp_1s_a1 = flash_write_sensitivity(10.0, 512.0, commits_per_s=1.0, block_bytes=4096, journal_factor=1.0, waf_values=(5.0,), h_framing=128.0)
    fw_per_rec_a2 = flash_write_sensitivity(10.0, 512.0, commits_per_s=10.0, block_bytes=4096, journal_factor=2.0, waf_values=(5.0,), h_framing=128.0)
    fw_grp_1s_a2 = flash_write_sensitivity(10.0, 512.0, commits_per_s=1.0, block_bytes=4096, journal_factor=2.0, waf_values=(5.0,), h_framing=128.0)
    assert math.isclose(fw_per_rec_a1["logical_payload_MB_per_day"], 442.368, rel_tol=1e-9)
    assert math.isclose(fw_per_rec_a1["logical_framed_MB_per_day"], 552.96, rel_tol=1e-9)
    assert math.isclose(fw_per_rec_a1["fs_aligned_GB_per_day"], 3.538944, rel_tol=1e-9)
    assert math.isclose(fw_grp_1s_a1["fs_aligned_GB_per_day"], 0.7077888, rel_tol=1e-9)
    assert math.isclose(fw_per_rec_a1["physical_GB_per_day_by_WAF"]["WAF_5"], 17.69472, rel_tol=1e-9)
    assert math.isclose(fw_grp_1s_a1["physical_GB_per_day_by_WAF"]["WAF_5"], 3.538944, rel_tol=1e-9)
    assert math.isclose(fw_per_rec_a2["physical_GB_per_day_by_WAF"]["WAF_5"], 35.38944, rel_tol=1e-9)
    assert math.isclose(fw_grp_1s_a2["physical_GB_per_day_by_WAF"]["WAF_5"], 7.077888, rel_tol=1e-9)

    # Availability & V2.1 Section 5.2 cohort example
    av_ok = compute_availability([1, 1, 0, 0, 0], [1, 1, 1, 1, 0], [1, 1, 1, 0, 0])
    assert math.isclose(av_ok["A_unconditional"], 0.4) and math.isclose(av_ok["A_conditional"], 2 / 3)
    assert compute_availability([0, 0], [0, 0], [0, 0])["A_conditional"] is None
    for bad_call in [
        lambda: usable_payload_capacity(64 * MIB, 65 * MIB, 0.25),
        lambda: usable_payload_capacity(64 * MIB, 4 * MIB, -0.1),
        lambda: compute_availability([1, 0], [1, 1], [0, 1]),
        lambda: compute_availability([], [], []),
        lambda: reconcile_cohort(100, 90, 5, 5, 5, 80, 5, 0, 5),
        lambda: reconcile_cohort(0, 0, 0, 0, 0, 0, 0, 0, 0),
    ]:
        try:
            bad_call()
            raise AssertionError("Expected ValueError was not raised")
        except ValueError:
            pass

    coh_v21 = reconcile_cohort(100, 95, 3, 2, 0, 88, 5, 1, 1)
    assert math.isclose(coh_v21["R_del"], 0.88, rel_tol=1e-12)
    assert math.isclose(coh_v21["R_del_given_comm"], 88 / 95, rel_tol=1e-12)
    assert math.isclose(coh_v21["L_comm"], 1 / 95, rel_tol=1e-12)
    coh_n0 = reconcile_cohort(50, 0, 35, 5, 10, 0, 0, 0, 0)
    assert coh_n0["L_comm"] is None and math.isclose(coh_n0["L_pre"], 0.7)

    fig2_checkpoints = {
        "t0_min": 0.0, "b0_MiB": round(B0 / MIB, 6),
        "t20_power_lost_min": 20.0, "b20_MiB": round((B0 + 1200 * r * s) / MIB, 6),
        "t40_power_on_min": 40.0, "b40_MiB": round((B0 + 1200 * r * s) / MIB, 6),
        "t42_detect_valid_min": 42.0, "b42_MiB": round((B0 + 1200 * r * s) / MIB, 6),
        "t60_wan_return_min": 60.0, "b60_reconn_MiB": round(res_comp.B_reconn_bytes / MIB, 6),
        "t62_sync_done_min": 62.0, "b62_sync_ret_MiB": round(res_comp.B_sync_retained_bytes / MIB, 6),
        "t_clear_min": round(60.0 + res_comp.total_recovery_seconds / 60.0, 4),
        "drain_only_s": round(res_comp.backlog_drain_seconds, 4),
        "total_recovery_after_wan_s": round(res_comp.total_recovery_seconds, 4),
        "C_payload_MiB": round(C_pay / MIB, 6),
    }

    return {
        "S_1h_MiB": round(S_1h / MIB, 6),
        "C_payload_MiB": round(C_pay / MIB, 6),
        "C_payload_discrete_records_512B": reg_sync_ovf.C_payload_discrete_records,
        "H_max_10rps_hours": round(H_max_10 / 3600.0, 6),
        "H_max_10krps_seconds": round(H_max_10k, 6),
        "B_1h_bytes": int(res_1h_64k.B_reconn_bytes),
        "B_1h_MiB": round(res_1h_64k.B_reconn_bytes / MIB, 6),
        "drain_1h_64KiBs_s": round(res_1h_64k.backlog_drain_seconds, 4),
        "drain_1h_16KiBs_s": round(res_1h_16k.backlog_drain_seconds, 4),
        "drain_1h_128kbps_eff_min": round(f6_128k.backlog_drain_seconds / 60.0, 4),
        "drain_1h_calm_r1_64KiBs_s": round(f5.backlog_drain_seconds, 4),
        "compound_40m_active_MiB": round(res_40m.B_reconn_bytes / MIB, 6),
        "compound_38m_reconn_MiB": round(res_comp.B_reconn_bytes / MIB, 6),
        "compound_38m_active_plus_120s_sync_MiB": round(res_comp.B_sync_retained_bytes / MIB, 6),
        "compound_38m_drain_only_s": round(res_comp.backlog_drain_seconds, 4),
        "compound_38m_total_recovery_s": round(res_comp.total_recovery_seconds, 4),
        "fig2_checkpoints": fig2_checkpoints,
        "reg_zero_B0_120s_sync_drain_s": round(reg_zero_b0.backlog_drain_seconds, 4),
        "reg_zero_B0_120s_sync_total_s": round(reg_zero_b0.total_recovery_seconds, 4),
        "reg_sync_overflow_MiB": round(reg_sync_ovf.overflow_sync_bytes / MIB, 6),
        "false_positive_8_82pct": fp_high,
        "false_positive_0_058pct": fp_low,
        "multinode_uncapped_water_filling_s": [round(x, 2) for x in wf_uncapped],
        "multinode_capped_site4_10KiBs_s": [round(x, 2) for x in wf_capped],
        "multinode_static_equal_share_node4_s": round(static_node4, 2),
        "multinode_wf_improvement_pct": round((1.0 - wf_uncapped[3] / static_node4) * 100.0, 2),
        "flash_write_eq6_a1_per_record": fw_per_rec_a1,
        "flash_write_eq6_a1_1s_batch": fw_grp_1s_a1,
        "flash_write_eq6_a2_per_record": fw_per_rec_a2,
        "flash_write_eq6_a2_1s_batch": fw_grp_1s_a2,
        "availability_example": av_ok,
        "cohort_v21_section5_2": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in coh_v21.items()},
        "all_checks_passed": True,
    }


if __name__ == "__main__":
    summary = run_symbolic_and_unit_tests()
    out_path = Path(__file__).resolve().parent.parent / "outputs" / "verify_capacity_v2_1_output.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    print(f"\nALL V2.1 SYMBOLIC, ANALYTICAL, BOUNDARY, AND REGRESSION TESTS PASSED -> {out_path}")
