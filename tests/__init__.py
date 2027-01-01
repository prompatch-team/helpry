import os

os.environ["PROMPATCH_ALERT_WEBHOOK"] = ""      # 시험이 서버를 띄워도 진짜 팀 디스코드로 알리지 않게, .env를 읽기 전에 비워 둬요 (apps/api/alerts.py)
