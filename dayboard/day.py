"""A dayboard "day" starts at day_start_hour local time, so late nights count toward the day you were living."""
from datetime import date, datetime, time, timedelta, tzinfo


def window(d: date, tz: tzinfo, day_start_hour: int) -> tuple[datetime, datetime]:
    start = datetime.combine(d, time(day_start_hour), tzinfo=tz)
    end = datetime.combine(d + timedelta(days=1), time(day_start_hour), tzinfo=tz)
    return start, end


def day_of(moment: datetime, tz: tzinfo, day_start_hour: int) -> date:
    local = moment.astimezone(tz)
    return (local - timedelta(hours=day_start_hour)).date()
