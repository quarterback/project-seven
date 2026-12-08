import argparse
import json
from .ledger import Ledger, TransactionError

def main(argv=None):
    p = argparse.ArgumentParser(description="Inspect a Project Seven transaction journal")
    p.add_argument("--db",required=True)
    p.add_argument("transaction_id")
    a = p.parse_args(argv)
    try:
        print(json.dumps(Ledger(a.db).snapshot(a.transaction_id),indent=2,ensure_ascii=False))
    except (TransactionError,OSError) as exc:
        p.exit(2,f"p7-transactions: {exc}\n")
    return 0
