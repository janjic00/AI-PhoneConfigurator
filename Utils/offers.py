from scraper.a1 import get_offers as get_a1_offers
# from scraper.yettel import get_offers as get_yettel_offers
# from scraper.mts import get_offers as get_mts_offers

def get_all_offers():
    a1 = get_a1_offers()
    # yettel = get_yettel_offers()
    # mts = get_mts_offers()
    return a1  # kasnije: return a1 + yettel + mts
