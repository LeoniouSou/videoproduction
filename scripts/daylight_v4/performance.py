"""Keep the delivery package’s internal tracking sheet compatible with approved projects."""
import csv

IDENTITY = ["video_id", "school", "project", "angle", "platform", "account", "post_id", "posted_on"]
METRICS = ["views","retention_3s_pct","avg_seconds","complete_pct","shares","dms","qualified"]
FIELDS = IDENTITY + ["window_h", *METRICS, "notes"]


def template(path, job=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=FIELDS)
        writer.writeheader()
        if job:
            writer.writerow(dict(video_id=job["id"],school=job["school"]["id"],
                                 project=job["project"],angle=job["topic"]["angle"]))
    return path
