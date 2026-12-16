"""Dashboard glossary for all 41 NSL-KDD observations, in raw field order.

See documentation/FEATURE_GUIDE.md for the schemas and explanations, and
ml_examples.py for sample generation. Importing this module reads no data.
"""

import ml_features as mf


SAMPLE = mf.ROOT / "data/demo_heldout_sample.csv"
EXAMPLE = mf.ROOT / "data/example_ml.csv"
SIZE = 400

_FORMATS = {
    "duration": "Seconds ≥ 0, e.g. 0 or 0.5",
    "count": "Whole number ≥ 0, e.g. 0 or 7",
    "rate": "0 to 1 inclusive, e.g. 0.25 for 25%",
    "zero_or_one": "0 or 1",
    "su": "0, 1 or 2",
    "category": "Exact code from training, including case",
}

# Use the ARFF order here, even where the dashboard requests a different order.
_GLOSSARY = {
    "duration_seconds": ("Duration", "How long the connection lasted, in seconds."),
    "protocol_type": ("Protocol", "The recorded network protocol, tcp, udp or icmp."),
    "service": ("Service", "The destination service code, such as http or ftp_data."),
    "flag": ("Connection status", "The recorded connection outcome, such as SF or REJ."),
    "bytes_sent": ("Bytes sent", "Data bytes sent from the source to the destination."),
    "bytes_received": ("Bytes received", "Data bytes sent back to the source."),
    "land": ("Matching endpoints", "1 if the source and destination have the same address and port."),
    "wrong_fragment": ("Invalid fragments", "Packet fragments marked as incorrect."),
    "urgent": ("Urgent packets", "Packets marked urgent during the connection."),
    "hot": ("Content indicators", "Count of events the dataset marked as potentially sensitive."),
    "num_failed_logins": ("Failed logins", "Login attempts that failed during this connection."),
    "logged_in": ("Login succeeded", "1 when a login succeeded during the connection."),
    "num_compromised": ("Compromise indicators", "Conditions the dataset marked as signs of compromise."),
    "root_shell": ("Root shell", "1 when the record indicates a command shell with administrator access."),
    "su_attempted": ("Root switch code", "Recorded code for an attempt to switch to root. Preserve code 2."),
    "num_root": ("Root accesses", "Accesses recorded with root privileges."),
    "num_file_creations": ("Files created", "File creation operations during the connection."),
    "num_shells": ("Shell prompts", "Command prompts observed in the connection."),
    "num_access_files": ("Access file operations", "Operations on files that control access."),
    "num_outbound_cmds": ("Outbound FTP commands", "Outgoing FTP commands. Zero throughout training, so no model uses it."),
    "is_host_login": ("Host login flag", "1 if the dataset marks a host login. Keep the supplied flag."),
    "is_guest_login": ("Guest login", "1 when the record marks the login as a guest login."),
    "count": ("Host count · 2 s", "Connections to this destination host in the past two seconds."),
    "srv_count": ("Service count · 2 s", "Connections using this service in the past two seconds."),
    "serror_rate": ("Host SYN errors · 2 s", "Share of recent connections to this host with a setup (SYN) error."),
    "srv_serror_rate": ("Service SYN errors · 2 s", "Share of recent connections using this service with a setup (SYN) error."),
    "rerror_rate": ("Host rejections · 2 s", "Share of recent connections to this host marked rejected (REJ)."),
    "srv_rerror_rate": ("Service rejections · 2 s", "Share of recent connections using this service marked rejected (REJ)."),
    "same_srv_rate": ("Same service · 2 s", "Share of recent connections to this host using this service."),
    "diff_srv_rate": ("Other services · 2 s", "Share of recent connections to this host using other services."),
    "srv_diff_host_rate": ("Other hosts · 2 s", "Share of recent connections using this service that went to other hosts."),
    "dst_host_count": ("Host history count", "Connections to this destination in the recorded connection history."),
    "dst_host_srv_count": ("Service history count", "Connections using this service in the recorded connection history."),
    "dst_host_same_srv_rate": ("Same service in history", "Share of this host's connection history using the current service."),
    "dst_host_diff_srv_rate": ("Other services in history", "Share of this host's connection history using other services."),
    "dst_host_same_src_port_rate": ("Same source port", "Share of this host's connection history using the current source port."),
    "dst_host_srv_diff_host_rate": ("Other hosts in history", "Share of this service's connection history going to other hosts."),
    "dst_host_serror_rate": ("Host SYN error history", "Share of this host's connection history with setup (SYN) errors."),
    "dst_host_srv_serror_rate": ("Service SYN error history", "Share of this service's connection history with setup (SYN) errors."),
    "dst_host_rerror_rate": ("Host rejection history", "Share of this host's connection history marked rejected (REJ)."),
    "dst_host_srv_rerror_rate": ("Service rejection history", "Share of this service's connection history marked rejected (REJ)."),
}

if list(_GLOSSARY) != mf.RAW:
    raise ValueError("The glossary must match all 41 fields in ml_features.RAW, in order.")

# The frontend reads these three strings by position.
REFERENCE = {
    name: [label, meaning, _FORMATS[mf.KINDS[name]]]
    for name, (label, meaning) in _GLOSSARY.items()
}
