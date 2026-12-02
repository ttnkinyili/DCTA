"""
Gate 3 (D3, D4, E1): Dataset-Specific Ingestion, Quality Auditing,
Domain Indicator Mapping, and Temporal Epoch Binning.
"""

from typing import Dict, List, Tuple, Any
import numpy as np
import pandas as pd

# Domain -> indicator -> normalization mode
HIKARI_SPECS: Dict[str, Dict[str, str]] = {
    "Network": {
        "flow_pkts_per_sec": "two_sided_log",
        "flow_SYN_flag_count": "one_sided_anomaly",
        "flow_RST_flag_count": "one_sided_anomaly",
        "flow_iat.avg": "two_sided_log",
    },
    "Data": {
        "payload_bytes_per_second": "two_sided_log",
        "fwd_pkts_payload.avg": "two_sided_log",
        "bwd_pkts_payload.avg": "two_sided_log",
    },
    "App": {
        "flow_duration": "two_sided_log",
        "fwd_PSH_flag_count": "one_sided_anomaly",
        "active.avg": "two_sided_log",
    },
}

TONIOT_SPECS: Dict[str, Dict[str, str]] = {
    "Network": {
        "duration": "two_sided_log",
        "src_pkts": "two_sided_log",
        "dst_pkts": "two_sided_log",
        "conn_ok": "binary_compliance",
    },
    "Data": {
        "src_bytes": "two_sided_log",
        "dst_bytes": "two_sided_log",
        "missed_bytes": "one_sided_anomaly",
        "ssl_ok": "binary_compliance",
    },
    "App": {
        "dns_ok": "binary_compliance",
        "http_ok": "binary_compliance",
        "weird_ok": "binary_compliance",
    },
}

UNSW_COLS = [
    "srcip", "sport", "dstip", "dsport", "proto", "state", "dur", "sbytes", "dbytes",
    "sttl", "dttl", "sloss", "dloss", "service", "Sload", "Dload", "Spkts", "Dpkts",
    "swin", "dwin", "stcpb", "dtcpb", "smeansz", "dmeansz", "trans_depth", "res_bdy_len",
    "Sjit", "Djit", "Stime", "Ltime", "Sintpkt", "Dintpkt", "tcprtt", "synack", "ackdat",
    "is_sm_ips_ports", "ct_state_ttl", "ct_flw_http_mthd", "is_ftp_login", "ct_ftp_cmd",
    "ct_srv_src", "ct_srv_dst", "ct_dst_ltm", "ct_src_ltm", "ct_src_dport_ltm",
    "ct_dst_sport_ltm", "ct_dst_src_ltm", "attack_cat", "Label",
]

UNSW_SPECS: Dict[str, Dict[str, str]] = {
    "Network": {
        "dur": "two_sided_log",
        "Sload": "two_sided_log",
        "Sjit": "one_sided_anomaly",
        "tcprtt": "one_sided_anomaly",
    },
    "Data": {
        "sbytes": "two_sided_log",
        "dbytes": "two_sided_log",
        "sloss": "one_sided_anomaly",
        "dloss": "one_sided_anomaly",
    },
    "App": {
        "ct_srv_src": "one_sided_anomaly",
        "ct_flw_http_mthd": "one_sided_anomaly",
        "trans_depth": "one_sided_anomaly",
    },
    "Device": {
        "sttl": "two_sided_log",
        "ct_state_ttl": "one_sided_anomaly",
    },
}

EDGE_IIOT_SPECS: Dict[str, Dict[str, str]] = {
    "Network": {
        "tcp.connection.rst": "one_sided_anomaly",
        "tcp.connection.syn": "one_sided_anomaly",
        "udp.time_delta": "two_sided_log",
        "icmp.seq_le": "one_sided_anomaly",
    },
    "App": {
        "mqtt.len": "two_sided_log",
        "mbtcp.len": "one_sided_anomaly",
        "dns.retransmission": "one_sided_anomaly",
    },
}


def audit_dataframe(df: pd.DataFrame, name: str, entity_col: str = None, ts_col: str = None, label_col: str = "label") -> Dict[str, Any]:
    report: Dict[str, Any] = {
        "dataset": name,
        "rows": int(len(df)),
        "cols": int(df.shape[1]),
        "missing_cells": int(df.isna().sum().sum()),
        "label_positive": int((df[label_col] == 1).sum()),
        "label_negative": int((df[label_col] == 0).sum()),
        "prevalence": float((df[label_col] == 1).mean()),
    }
    if entity_col and entity_col in df.columns:
        report["unique_entities"] = int(df[entity_col].nunique())
    if ts_col and ts_col in df.columns:
        ts = pd.to_numeric(df[ts_col], errors="coerce").dropna()
        report["ts_min"] = float(ts.min())
        report["ts_max"] = float(ts.max())
        report["ts_span_sec"] = float(ts.max() - ts.min())
        report["ts_non_null"] = int(len(ts))
    return report


def load_hikari(path: str, max_rows: int = None) -> Tuple[pd.DataFrame, Dict[str, Dict[str, str]]]:
    df = pd.read_csv(path, nrows=max_rows, low_memory=False)
    df["entity_id"] = df["originh"].astype(str)
    df["label"] = df["Label"].astype(int)
    df["attack_cat"] = df["traffic_category"].astype(str)
    df["event_ts"] = np.nan
    return df, HIKARI_SPECS


def load_toniot(path: str, max_rows: int = None) -> Tuple[pd.DataFrame, Dict[str, Dict[str, str]]]:
    df = pd.read_csv(path, nrows=max_rows, low_memory=False)
    df["entity_id"] = df["src_ip"].astype(str)
    df["label"] = df["label"].astype(int)
    df["attack_cat"] = df["type"].astype(str)
    df["event_ts"] = np.nan
    # Deterministic binary compliance indicators from recorded fields
    df["conn_ok"] = df["conn_state"].isin(["SF", "S1", "CON"]).astype(float)
    df["ssl_ok"] = np.where(df["ssl_established"].astype(str).str.lower().isin(["true", "1", "yes"]), 1.0,
                            np.where(df["service"].astype(str) == "ssl", 0.0, 1.0))
    df["dns_ok"] = np.where(df["dns_rejected"].astype(str).str.lower().isin(["true", "1"]), 0.0, 1.0)
    df["http_ok"] = np.where(pd.to_numeric(df["http_status_code"], errors="coerce").fillna(200) >= 400, 0.0, 1.0)
    df["weird_ok"] = np.where(df["weird_notice"].astype(str).isin(["-", "nan", ""]), 1.0, 0.0)
    return df, TONIOT_SPECS


def load_unsw(path: str, max_rows: int = None) -> Tuple[pd.DataFrame, Dict[str, Dict[str, str]]]:
    df = pd.read_csv(path, names=UNSW_COLS, nrows=max_rows, low_memory=False)
    df["entity_id"] = df["srcip"].astype(str)
    df["label"] = pd.to_numeric(df["Label"], errors="coerce").fillna(0).astype(int)
    df["attack_cat"] = df["attack_cat"].fillna("Normal").astype(str).str.strip()
    df["event_ts"] = pd.to_numeric(df["Stime"], errors="coerce")
    df = df.sort_values("event_ts").reset_index(drop=True)
    return df, UNSW_SPECS


def load_edge_iiot(path: str, max_rows: int = None) -> Tuple[pd.DataFrame, Dict[str, Dict[str, str]]]:
    df = pd.read_csv(path, nrows=max_rows, low_memory=False)
    df["entity_id"] = "edge_node_unattributed"
    df["label"] = pd.to_numeric(df["Attack_label"], errors="coerce").fillna(0).astype(int)
    df["attack_cat"] = df["Attack_type"].astype(str)
    df["event_ts"] = np.nan
    return df, EDGE_IIOT_SPECS
