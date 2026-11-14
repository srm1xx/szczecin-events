from app.scraping.adapters.filharmonia import FilharmoniaAdapter
from app.scraping.adapters.muz13 import Muz13Adapter
from app.scraping.adapters.teatr_kana import TeatrKanaAdapter
from app.scraping.base import SourceAdapter

ADAPTERS: dict[str, SourceAdapter] = {
    adapter.key: adapter for adapter in (Muz13Adapter(), FilharmoniaAdapter(), TeatrKanaAdapter())
}
