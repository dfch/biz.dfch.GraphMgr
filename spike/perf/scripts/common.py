"""Shared constants and helpers of the GraphMgr perf spike scripts (FEAT feat-3-spike-base, Task 170.160).

One definition each, imported by the scripts of this directory (the directory of the running script is on
``sys.path``): the host of every host run (README section 2), the dataset seed (README 4.4), the record timestamp
format (README 12.1) and the batch name stamp (README 12.1). Standard library only.
"""

import datetime

# README section 2: host_run -> host.
HOST_OF_RUN = {"nxt": "nxt", "nxt-w8": "nxt", "jsys0": "jsys0", "jsys1": "jsys1", "dgx2": "dgx2"}
# README 4.4: the seed of every dataset.
SEED = 20261213


def utc_now() -> str:
    """UTC timestamp yyyy-MM-ddTHH:mm:ss.fffZ (README 12.1, field ``timestamp``)."""
    return datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def batch_stamp() -> str:
    """UTC time yyyyMMddTHHmmssZ, the start stamp of batch and run names (README 12.1)."""
    return datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ")
