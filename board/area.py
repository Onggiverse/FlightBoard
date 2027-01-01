"""The area the board looks at: a middle, and how far around it. Every source of flights that can limit its question asks here."""
from typing import NamedTuple, Optional

ONLINE_MI = 60        # how far an online source looks while no area is chosen and every flight is listed


class Area(NamedTuple):
    lat: Optional[float]   # None until somebody has set a location
    lon: Optional[float]
    miles: float           # from the middle to the edge


def area(cfg, otherwise=ONLINE_MI):
    """What a source has to cover. Ask each time, because the settings can change while the board runs.

    otherwise: how far to look while no area is chosen. A source that charges for each flight can give less.
    """
    loc, overhead = cfg["location"], cfg["board"]["radius_mi"] * 1.2   # a little more, so that flights don't come and go at the edge
    everything = cfg.get("look", {}).get("show", "all") == "all"
    chosen = loc.get("area_mi")
    if chosen is None:
        miles = max(overhead, otherwise if everything else 0)
    else:
        miles = chosen if everything else max(chosen, overhead)
    return Area(loc["lat"], loc["lon"], miles)
