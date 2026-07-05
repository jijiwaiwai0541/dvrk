from __future__ import print_function

import argparse
import glob
import os
import re
import sys

try:
    import cloudpickle as pickle
except ImportError:
    import pickle
import numpy as np
import pandas as pd

# Keep compatibility with the legacy package layout (Python2-style imports in this repo).
THIS_DIR = os.path.dirname(os.path.abspath(__file__))
IDENT_DIR = os.path.join(THIS_DIR, "identification")
DATA_DIR = os.path.join(THIS_DIR, "data")
if IDENT_DIR not in sys.path:
    sys.path.insert(0, IDENT_DIR)
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)
if DATA_DIR not in sys.path:
    sys.path.insert(0, DATA_DIR)

try:
    _dp = __import__("data_processing", fromlist=["*"])
except ImportError:
    _dp = __import__("identification.data_processing", fromlist=["*"])

butter_filtfilt = _dp.butter_filtfilt
diff_and_filt_data = _dp.diff_and_filt_data
gen_regressor = _dp.gen_regressor


def _re_fullmatch(pattern, text):
    return re.match(r"(?:" + pattern + r")\Z", text)


def _norm_col_name(name):
    name = str(name).strip().lower()
    # Remove unit tags, e.g. [deg_s], [Nm], [sec]
    name = re.sub(r"\[.*?\]", "", name)
    name = name.replace(" ", "")
    return name


def _find_group(cols_norm, patterns):
    idx = []
    for i, c in enumerate(cols_norm):
        for p in patterns:
            m = _re_fullmatch(p, c)
            if m:
                idx.append((int(m.group(1)), i))
                break
    idx.sort(key=lambda x: x[0])
    return [i for _, i in idx]


def _find_time_col(cols_norm):
    for i, c in enumerate(cols_norm):
        if c in {"t", "time", "timestamp", "zeit", "zeitsec"}:
            return i
        if _re_fullmatch(r"(time|zeit)_?s(ec)?", c):
            return i
    return None


def _extract_q_dq_tau_from_named_columns(df):
    """Parse common named-column layouts, including KUKA export names."""
    raw_cols = [str(c) for c in df.columns]
    cols_norm = [_norm_col_name(c) for c in raw_cols]

    q_idx = _find_group(cols_norm, [r"q_?(\d+)", r"axispos_?act(\d+)", r"istposition_?(\d+)"])
    dq_idx = _find_group(cols_norm, [r"dq_?(\d+)", r"axisvel_?act(\d+)", r"velocity_?(\d+)"])
    ddq_idx = _find_group(cols_norm, [r"ddq_?(\d+)", r"axisacc_?act(\d+)", r"acceleration_?(\d+)"])
    tau_idx = _find_group(
        cols_norm,
        [r"tau_?(\d+)", r"geartorq_?act(\d+)", r"axistorq_?act(\d+)", r"istmoment_?(\d+)"],
    )
    t_idx = _find_time_col(cols_norm)

    if not q_idx or not dq_idx or not tau_idx:
        return None

    if not (len(q_idx) == len(dq_idx) == len(tau_idx)):
        raise ValueError("Named columns found, but q/dq/tau counts are inconsistent.")

    q = df.iloc[:, q_idx].values.astype(float)
    dq = df.iloc[:, dq_idx].values.astype(float)
    tau = df.iloc[:, tau_idx].values.astype(float)
    ddq = df.iloc[:, ddq_idx].values.astype(float) if ddq_idx and len(ddq_idx) == len(q_idx) else None
    t = df.iloc[:, t_idx].values.astype(float) if t_idx is not None else None

    # Convert degree-based columns to SI rad/rad/s/rad/s^2 when needed.
    q_units = " ".join(raw_cols[i].lower() for i in q_idx)
    dq_units = " ".join(raw_cols[i].lower() for i in dq_idx)
    ddq_units = " ".join(raw_cols[i].lower() for i in ddq_idx) if ddq is not None else ""
    deg2rad = np.pi / 180.0

    q_is_kuka_axispos = all("axispos_act" in cols_norm[i] for i in q_idx)
    if q_is_kuka_axispos or ("deg" in q_units):
        q = q * deg2rad
    if "deg" in dq_units:
        dq = dq * deg2rad
    if ddq is not None and ("deg" in ddq_units):
        ddq = ddq * deg2rad

    return t, q, dq, ddq, tau


def load_external_trajectory(csv_path):
    """
    Supported CSV formats:
    1) Named columns:
       - q1..qN, dq1..dqN, tau1..tauN
       - KUKA-like AxisPos_Act*, AxisVel_Act*, GearTorq_Act*, optional AxisAcc_Act*
       - optional time column (time/timestamp/zeit)
    2) No header, 3N columns in order: [q1..qN, dq1..dqN, tau1..tauN]
    """
    # sep=None lets pandas infer delimiters such as ',' or ';'.
    df = pd.read_csv(csv_path, sep=None, engine="python")
    parsed = _extract_q_dq_tau_from_named_columns(df)
    if parsed is not None:
        return parsed

    raw = pd.read_csv(csv_path, header=None, sep=None, engine="python").values.astype(float)
    if raw.shape[1] % 3 != 0:
        raise ValueError(
            "CSV format not recognized. Need named columns (q,dq,tau) or 3N unnamed columns."
        )

    dof = raw.shape[1] // 3
    q = raw[:, :dof]
    dq = raw[:, dof:2 * dof]
    tau = raw[:, 2 * dof:]
    return None, q, dq, None, tau


def _infer_fs_from_t(t):
    dt = np.diff(t)
    dt = dt[dt > 0]
    if dt.size == 0:
        raise ValueError("Cannot infer sampling frequency from time column.")
    return 1.0 / np.median(dt)


def _sort_key(path):
    parts = re.split(r"(\d+)", path)
    key = []
    for part in parts:
        if part.isdigit():
            key.append(int(part))
        else:
            key.append(part.lower())
    return key


def _resolve_csv_paths(args):
    paths = []
    if args.csv:
        paths.extend(args.csv)

    if args.csv_dir:
        pattern = os.path.join(args.csv_dir, args.csv_pattern)
        paths.extend(glob.glob(pattern))

    paths = sorted(set(paths), key=_sort_key)
    if not paths:
        raise ValueError("No CSV files found. Use --csv or --csv-dir.")

    missing = [p for p in paths if not os.path.exists(p)]
    if missing:
        raise ValueError("CSV file(s) not found: {}".format(missing))

    return paths


def _filter_with_csv_ddq(dof, h, t, q_raw, dq_raw, ddq_raw, tau_raw, fc_q, fc_dq, fc_ddq, fc_tau, cut_num, filter_order):
    q_f = np.zeros_like(q_raw)
    dq_f = np.zeros_like(dq_raw)
    ddq_f = np.zeros_like(ddq_raw)
    tau_f = np.zeros_like(tau_raw)

    wc_q = [fc_q * 2 * np.pi * h] * dof
    wc_dq = [fc_dq * 2 * np.pi * h] * dof
    wc_ddq = [fc_ddq * 2 * np.pi * h] * dof
    wc_tau = [fc_tau * 2 * np.pi * h] * dof

    for i in range(dof):
        q_f[:, i] = butter_filtfilt(filter_order, wc_q[i], q_raw[:, i])
        dq_f[:, i] = butter_filtfilt(filter_order, wc_dq[i], dq_raw[:, i])
        ddq_f[:, i] = butter_filtfilt(filter_order, wc_ddq[i], ddq_raw[:, i])
        tau_f[:, i] = butter_filtfilt(filter_order, wc_tau[i], tau_raw[:, i])

    if cut_num > 0:
        return (
            t[cut_num:-cut_num],
            q_f[cut_num:-cut_num, :],
            dq_f[cut_num:-cut_num, :],
            ddq_f[cut_num:-cut_num, :],
            tau_f[cut_num:-cut_num, :],
        )

    return t, q_f, dq_f, ddq_f, tau_f


def load_robot_model(pkl_path):
    data_mod = sys.modules.get("data")
    if data_mod is not None:
        data_mod_file = str(getattr(data_mod, "__file__", "")).lower()
        if DATA_DIR.lower() not in data_mod_file:
            del sys.modules["data"]

    # Register both package-style and legacy top-level module aliases.
    try:
        mod = __import__("data.robot_model_data", fromlist=["*"])
        sys.modules["robot_model_data"] = mod
    except ImportError:
        pass

    # Some legacy py2 pickles were written in text mode on Windows.
    # Try binary first; Python 3 needs an explicit encoding for py2 pickles.
    last_err = None
    for mode in ["rb", "r"]:
        try:
            with open(pkl_path, mode) as f:
                if sys.version_info[0] >= 3 and mode == "rb":
                    return pickle.load(f, encoding="latin1")
                return pickle.load(f)
        except Exception as e:
            last_err = e

    raise last_err


def main():
    parser = argparse.ArgumentParser(
        description="Run dynamics identification using an existing robot model pkl and external trajectory CSV."
    )
    parser.add_argument("--model-pkl", required=True, help="Path to robot model .pkl")
    parser.add_argument("--csv", nargs="+", default=None, help="Path(s) to trajectory CSV")
    parser.add_argument("--csv-dir", default=None, help="Directory containing trajectory CSV files")
    parser.add_argument(
        "--csv-pattern",
        default=os.path.join("*", "NextGenDrive_dynamics_rad.csv"),
        help="Glob pattern under --csv-dir for batch identification",
    )
    parser.add_argument("--fs", type=float, default=None, help="Sampling frequency in Hz; optional if CSV has time column")
    parser.add_argument("--param-space", choices=["base", "bary"], default="base")

    parser.add_argument("--fc-q", type=float, default=6.0, help="Cutoff frequency for q filtering (Hz)")
    parser.add_argument("--fc-dq", type=float, default=6.0, help="Cutoff frequency for dq filtering (Hz)")
    parser.add_argument("--fc-ddq", type=float, default=6.0, help="Cutoff frequency for ddq filtering (Hz)")
    parser.add_argument("--fc-tau", type=float, default=6.0, help="Cutoff frequency for tau filtering (Hz)")
    parser.add_argument("--filter-order", type=int, default=6)
    parser.add_argument("--cut-num", type=int, default=200, help="Trim samples on each side after filtering")
    parser.add_argument(
        "--use-csv-ddq",
        action="store_true",
        help="Use ddq from CSV (if present) instead of differentiating dq.",
    )

    parser.add_argument(
        "--x-param",
        default=None,
        help="Existing identified parameter CSV. If set, skip least squares and only validate/predict.",
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Directory for output result files. Defaults to the first CSV folder, or --csv-dir.",
    )
    parser.add_argument("--save-prefix", default="ident_result", help="Prefix for output CSV files")
    args = parser.parse_args()

    model = load_robot_model(args.model_pkl)
    csv_paths = _resolve_csv_paths(args)

    q_parts = []
    dq_parts = []
    ddq_parts = []
    tau_parts = []
    t_parts = []
    sample_counts = []
    filtered_counts = []
    fs_values = []

    for csv_path in csv_paths:
        t_raw, q_raw, dq_raw, ddq_raw, tau_raw = load_external_trajectory(csv_path)

        n = q_raw.shape[0]
        dof = q_raw.shape[1]
        if dq_raw.shape != q_raw.shape or tau_raw.shape != q_raw.shape:
            raise ValueError("q/dq/tau shape mismatch in {}.".format(csv_path))

        if dof != model.dof:
            raise ValueError("DoF mismatch in {}: model={}, data={}".format(csv_path, model.dof, dof))

        if t_raw is not None:
            fs_from_t = _infer_fs_from_t(t_raw)
            fs = args.fs if args.fs is not None else fs_from_t
            t = t_raw - t_raw[0]
        else:
            if args.fs is None:
                raise ValueError("CSV has no time column, so --fs is required: {}".format(csv_path))
            fs = args.fs
            t = np.arange(n, dtype=float) / fs

        h = 1.0 / fs

        if args.use_csv_ddq:
            if ddq_raw is None:
                raise ValueError("--use-csv-ddq is set, but CSV has no ddq columns: {}".format(csv_path))
            t_f, q_f, dq_f, ddq_f, tau_f = _filter_with_csv_ddq(
                dof=dof,
                h=h,
                t=t,
                q_raw=q_raw,
                dq_raw=dq_raw,
                ddq_raw=ddq_raw,
                tau_raw=tau_raw,
                fc_q=args.fc_q,
                fc_dq=args.fc_dq,
                fc_ddq=args.fc_ddq,
                fc_tau=args.fc_tau,
                cut_num=args.cut_num,
                filter_order=args.filter_order,
            )
        else:
            t_f, q_f, dq_f, ddq_f, tau_f, _, _ = diff_and_filt_data(
                dof=dof,
                h=h,
                t=t,
                q_raw=q_raw,
                dq_raw=dq_raw,
                tau_raw=tau_raw,
                fc_q=np.array([args.fc_q]),
                fc_tau=np.array([args.fc_tau]),
                fc_dq=np.array([args.fc_dq]),
                fc_ddq=np.array([args.fc_ddq]),
                cut_num=args.cut_num,
                filter_order=args.filter_order,
            )

        q_parts.append(q_f)
        dq_parts.append(dq_f)
        ddq_parts.append(ddq_f)
        tau_parts.append(tau_f)
        t_parts.append(t_f)
        sample_counts.append(n)
        filtered_counts.append(q_f.shape[0])
        fs_values.append(fs)
        print("Loaded {}: {} samples -> {} filtered samples, fs={:.6f} Hz".format(
            csv_path, n, q_f.shape[0], fs
        ))

    q_f = np.vstack(q_parts)
    dq_f = np.vstack(dq_parts)
    ddq_f = np.vstack(ddq_parts)
    tau_f = np.vstack(tau_parts)
    dof = q_f.shape[1]

    if args.param_space == "base":
        param_num = int(model.base_num)
        H_func = model.H_b_func
    else:
        param_num = len(model.bary_param)
        H_func = model.H_func

    W, tau_s = gen_regressor(param_num, H_func, q_f, dq_f, ddq_f, tau_f)

    if args.x_param:
        x_ols = np.loadtxt(args.x_param, delimiter=",").reshape(-1)
        if x_ols.size != param_num:
            raise ValueError(
                "--x-param length mismatch: expected {}, got {}".format(param_num, x_ols.size)
            )
        mode = "validation"
    else:
        try:
            x_ols = np.linalg.lstsq(W, tau_s, rcond=None)[0]
        except TypeError:
            # Compatibility with older NumPy in Python 2.7 environments.
            x_ols = np.linalg.lstsq(W, tau_s)[0]
        mode = "identification"

    tau_pred = np.dot(W, x_ols).reshape(-1, dof)
    tau_meas = tau_s.reshape(-1, dof)

    rmse = np.sqrt(np.mean((tau_pred - tau_meas) ** 2, axis=0))
    nrmse = rmse / (np.std(tau_meas, axis=0) + 1e-12)

    print("=== {} Finished ===".format(mode.capitalize()))
    print("Model pkl: {}".format(args.model_pkl))
    print("CSV files: {}".format(len(csv_paths)))
    for csv_path in csv_paths:
        print("  {}".format(csv_path))
    print("DoF      : {}".format(dof))
    print("Sampling frequency used: {:.6f} Hz".format(np.median(fs_values)))
    print("Samples  : {} (filtered to {})".format(sum(sample_counts), sum(filtered_counts)))
    print("Mode     : {}".format(mode))
    if args.x_param:
        print("x param  : {}".format(args.x_param))
    print("Param space: {}, param_num={}".format(args.param_space, param_num))
    print("RMSE per joint:", rmse)
    print("NRMSE per joint:", nrmse)

    if args.out_dir:
        out_dir = os.path.abspath(args.out_dir)
    elif args.csv_dir:
        out_dir = os.path.abspath(args.csv_dir)
    else:
        out_dir = os.path.dirname(os.path.abspath(csv_paths[0]))
    if not os.path.exists(out_dir):
        os.makedirs(out_dir)
    pfx = os.path.join(out_dir, args.save_prefix)
    if args.x_param:
        np.savetxt(pfx + "_x_used.csv", x_ols.reshape(1, -1), delimiter=",")
    else:
        np.savetxt(pfx + "_x_ols.csv", x_ols.reshape(1, -1), delimiter=",")
    np.savetxt(pfx + "_rmse.csv", rmse.reshape(1, -1), delimiter=",")
    np.savetxt(pfx + "_nrmse.csv", nrmse.reshape(1, -1), delimiter=",")
    np.savetxt(pfx + "_tau_meas.csv", tau_meas, delimiter=",")
    np.savetxt(pfx + "_tau_pred.csv", tau_pred, delimiter=",")
    print("Saved results with prefix: {}".format(pfx))


if __name__ == "__main__":
    main()
