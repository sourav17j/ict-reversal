from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

SESSION_ZONES={"Asia":"Asia/Tokyo","London":"Europe/London","New York":"America/New_York"}

def session_status(timestamp=None, display_timezone="Asia/Kolkata", custom_crypto=None):
    if timestamp is None: timestamp=datetime.now(timezone.utc)
    if timestamp.tzinfo is None: raise ValueError("timestamp must be timezone-aware")
    utc=timestamp.astimezone(timezone.utc); local=utc.astimezone(ZoneInfo(display_timezone))
    def inside(zone, start, end):
        z=utc.astimezone(ZoneInfo(zone)).time().replace(tzinfo=None)
        a=time.fromisoformat(start); b=time.fromisoformat(end)
        return a<=z<b if a<b else (z>=a or z<b)
    sessions={"Asian":inside("Asia/Tokyo","09:00","18:00"),"London":inside("Europe/London","08:00","17:00"),
              "New York AM":inside("America/New_York","08:00","12:00"),"New York PM":inside("America/New_York","12:00","17:00")}
    if custom_crypto:
        sessions["Crypto custom"]={k:inside("UTC",v[0],v[1]) for k,v in custom_crypto.items()}
    return {"utc":utc.isoformat(),"local":local.isoformat(),"timezone":display_timezone,"sessions":sessions}
