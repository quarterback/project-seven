"""The county's existing system, as it might look after thirty years: one flat
business registration file with coded fields, uppercase names and dates stored as
YYYYMMDD text. It has no API and knows nothing about the exchange.

The adapter in county.py is the only thing that changes to join the exchange.
This module stands in for the old system and is left as it is.
"""
from ..common import Store

SCHEMA = """
CREATE TABLE IF NOT EXISTS BUSREG (
  REG_NO     TEXT PRIMARY KEY,   -- 'KBC' + 6 digits
  UBI_NO     TEXT,               -- state business identifier, added 2009
  BUS_NM     TEXT NOT NULL,      -- uppercase, 30 characters
  SITUS_LN   TEXT NOT NULL,      -- uppercase, 30 characters
  SITUS_CTY  TEXT NOT NULL,      -- community name, uppercase
  ZIP_CD     TEXT NOT NULL,
  SIC_CD     TEXT,               -- the county's own activity codes
  HOME_FL    TEXT NOT NULL,      -- 'Y' run from a residence
  TRAF_FL    TEXT NOT NULL,      -- 'Y' daily traffic on county roads
  APN        TEXT,
  STAT_CD    TEXT NOT NULL,      -- 'A' active, 'P' pending, 'D' denied
  ORIG_DT    TEXT,               -- YYYYMMDD
  EXP_DT     TEXT,               -- YYYYMMDD
  FEE_AMT    TEXT NOT NULL       -- '0025.00'
);
CREATE TABLE IF NOT EXISTS BUSHIST (
  REG_NO TEXT NOT NULL, TRAN_DT TEXT NOT NULL, TRAN_CD TEXT NOT NULL, FEE_AMT TEXT NOT NULL, REMARK TEXT
);
CREATE TABLE IF NOT EXISTS PENDQ (
  Q_NO INTEGER PRIMARY KEY AUTOINCREMENT, REG_NO TEXT NOT NULL, Q_CD TEXT NOT NULL, Q_DT TEXT NOT NULL, Q_STAT TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS NEXTNO (K TEXT PRIMARY KEY, V INTEGER NOT NULL);
"""

# The county's activity codes, kept since the 1990s.
SIC = {"retail": "RT", "food_service": "FS", "alcohol": "LQ", "tobacco_vape": "TB", "fuel": "FU", "construction": "CN",
       "professional": "PR", "personal_care": "PC", "auto_repair": "AR", "agriculture": "AG", "lodging": "LG",
       "manufacturing": "MF", "transport": "TR", "health": "HC", "child_care": "CC", "home_services": "HS",
       "online": "MO", "other": "ZZ"}
SIC_BACK = {v: k for k, v in SIC.items()}
TRAN = {"NEW": "new registration", "RNW": "renewal", "LRN": "late renewal", "APV": "approved after review",
        "DNY": "denied after review"}

db = Store("county-kettle-butte-legacy", SCHEMA)


def next_reg_no():
    with db.lock, db.connect() as c:
        row = c.execute("SELECT V FROM NEXTNO WHERE K = 'REG'").fetchone()
        n = (row[0] if row else 200) + 1
        c.execute("INSERT OR REPLACE INTO NEXTNO VALUES ('REG', ?)", (n,))
    return f"KBC{n:06d}"


def amt(cents):
    return f"{cents // 100:04d}.{cents % 100:02d}"


def cents(text):
    whole, frac = text.split(".")
    return int(whole) * 100 + int(frac)


def ymd(d):
    return d.strftime("%Y%m%d") if d else None
