"""Standalone customer-table command (also used by the end-to-end pipeline)."""
import argparse
from pathlib import Path
import pandas as pd
from src.quality_report import classify_workbook,reconcile,write_quality
from src.features import build_customer_table
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--raw",required=True); p.add_argument("--out",default="reports/antbox")
    args=p.parse_args(); out=Path(args.out)
    data=classify_workbook(args.raw,"config/stockcode_classes.csv")
    ledger,waterfall,breakdown=reconcile(data)
    print(write_quality(data,ledger,waterfall,breakdown,args.raw,out),flush=True)
    t=build_customer_table(ledger,pd.Timestamp("2011-12-10"))
    # Descriptive full-history table uses as-of peer threshold, not a model input.
    t["wholesale_flag"]=t.active & t.net_gbp_365.ge(t.loc[t.active,"net_gbp_365"].quantile(.95))
    t.to_csv(out/"customer_table.csv",index=False)
    print("customer table rows:",len(t),flush=True)
if __name__=="__main__": main()
