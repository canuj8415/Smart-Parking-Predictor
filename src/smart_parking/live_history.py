"""Append-only record of every live-feed refresh / live-frame analysis made by the app."""
import csv
import json
from datetime import datetime,timedelta,timezone
from pathlib import Path
from .provenance import ROOT

PATH=ROOT/'data'/'live_history'/'predictions.jsonl'
FIELDS=['timestamp','source','detail','vehicles','total_spaces','occupied','free','uncertain','model','latency_s']


def record(source,detail='',vehicles=None,total_spaces=None,occupied=None,free=None,uncertain=None,model='',latency_s=None,path=PATH):
    row=dict(timestamp=datetime.now(timezone.utc).isoformat(timespec='seconds'),source=source,detail=str(detail),vehicles=vehicles,
        total_spaces=total_spaces,occupied=occupied,free=free,uncertain=uncertain,model=model,
        latency_s=None if latency_s is None else round(float(latency_s),3))
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a',encoding='utf-8') as stream:stream.write(json.dumps(row)+'\n')
    return row


def load(path=PATH):
    """All readable rows, oldest first; a corrupt line is skipped rather than hiding the rest."""
    path=Path(path);rows=[]
    if not path.exists():return rows
    for line in path.read_text(encoding='utf-8').splitlines():
        try:row=json.loads(line)
        except ValueError:continue
        if isinstance(row,dict) and row.get('timestamp'):rows.append(row)
    return rows


def filter_rows(rows,source=None,hours=None,now=None):
    cutoff=(now or datetime.now(timezone.utc))-timedelta(hours=hours) if hours else None
    out=[]
    for row in rows:
        if source and row.get('source')!=source:continue
        if cutoff:
            try:
                if datetime.fromisoformat(row['timestamp'])<cutoff:continue
            except ValueError:continue
        out.append(row)
    return out


def export_csv(rows,path):
    with Path(path).open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=FIELDS,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
    return Path(path)
