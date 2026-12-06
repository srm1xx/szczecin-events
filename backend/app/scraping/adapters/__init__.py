from app.scraping.adapters.enea_arena import EneaArenaAdapter
from app.scraping.adapters.filharmonia import FilharmoniaAdapter
from app.scraping.adapters.muz13 import Muz13Adapter
from app.scraping.adapters.muzeum import MuzeumAdapter
from app.scraping.adapters.opera import OperaAdapter
from app.scraping.adapters.pionier import PionierAdapter
from app.scraping.adapters.teapp import PLECIUGA, WSPOLCZESNY
from app.scraping.adapters.teatr_kana import TeatrKanaAdapter
from app.scraping.adapters.teatr_polski import TeatrPolskiAdapter
from app.scraping.adapters.trafo import TrafoAdapter
from app.scraping.adapters.tribe import TribeEventsAdapter
from app.scraping.adapters.wiadomosci import WiadomosciAdapter
from app.scraping.adapters.zamek import ZamekAdapter
from app.scraping.base import SourceAdapter

ADAPTERS: dict[str, SourceAdapter] = {
    adapter.key: adapter
    for adapter in (
        Muz13Adapter(),
        FilharmoniaAdapter(),
        TeatrKanaAdapter(),
        OperaAdapter(),
        WSPOLCZESNY,
        PLECIUGA,
        TeatrPolskiAdapter(),
        TrafoAdapter(),
        ZamekAdapter(),
        PionierAdapter(),
        EneaArenaAdapter(),
        MuzeumAdapter(),
        TribeEventsAdapter("mok", "https://mok.szczecin.pl", skip_categories=("Zajęcia cykliczne",)),
        WiadomosciAdapter(),
    )
}
