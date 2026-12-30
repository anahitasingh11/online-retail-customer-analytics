"""Rebuild all AntBox outputs from the two-sheet UCI workbook."""
import argparse
from pathlib import Path
import pandas as pd
from src.quality_report import classify_workbook,reconcile,write_quality,verify_raw_prefixes
from src.features import build_customer_table
from src.backtest import run_backtest,CUTOFFS
from src.policy import write_policy
from src.stretch import write_stretch

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw",required=True,help="Path to online_retail_II.xlsx")
    p.add_argument("--out",default="reports/antbox")
    p.add_argument("--app-data",default="app/data")
    args=p.parse_args(); out=Path(args.out)
    classified=classify_workbook(args.raw,"config/stockcode_classes.csv")
    ledger,w,b=reconcile(classified)
    print(write_quality(classified,ledger,w,b,args.raw,out),flush=True)
    verify_raw_prefixes(classified,CUTOFFS,"config/stockcode_classes.csv",out)
    del classified
    t=build_customer_table(ledger,"2011-12-10")
    t["wholesale_flag"]=t.active & t.net_gbp_365.ge(t.loc[t.active,"net_gbp_365"].quantile(.95))
    t.to_csv(out/"customer_table.csv",index=False)
    print("Customer table",len(t),"unique:",t.CustomerID.is_unique,flush=True)
    final=run_backtest(ledger,out,args.app_data)
    write_policy(final,out)
    write_stretch(out)
if __name__=="__main__": main()
