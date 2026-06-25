from datetime import datetime, timedelta


DATE_FORMATS = ("%d.%m.%Y %H:%M", "%Y-%m-%d %H:%M")


def parse_deadline(value: str) -> str | None:
    value = value.strip()
    if value in {"-", "нет", "Нет", "пропустить"}:
        return None

    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(value, date_format).isoformat(sep=" ")
        except ValueError:
            continue
    raise ValueError("Use date format DD.MM.YYYY HH:MM")


def normalize_tags(value: str) -> str | None:
    value = value.strip()
    if value in {"-", "нет", "Нет", "пропустить"}:
        return None

    tags: list[str] = []
    for raw_tag in value.split(","):
        tag = raw_tag.strip().lower()
        if tag and tag not in tags:
            tags.append(tag)
    return ", ".join(tags) if tags else None


def period_bounds(period: str) -> tuple[str, str, str]:
    now = datetime.now().replace(microsecond=0)
    if period == "week":
        start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0)
        end = start + timedelta(days=7)
        title = "за текущую неделю"
    elif period == "month":
        start = now.replace(day=1, hour=0, minute=0, second=0)
        if start.month == 12:
            end = start.replace(year=start.year + 1, month=1)
        else:
            end = start.replace(month=start.month + 1)
        title = "за текущий месяц"
    elif period == "year":
        start = now.replace(month=1, day=1, hour=0, minute=0, second=0)
        end = start.replace(year=start.year + 1)
        title = "за текущий год"
    else:
        raise ValueError("Unknown stats period")

    return start.isoformat(sep=" "), end.isoformat(sep=" "), title
