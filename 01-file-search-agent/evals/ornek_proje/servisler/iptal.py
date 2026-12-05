from .posta import gonder
from .sabitler import SABLON_IPTAL


def iptal_et(istek):
    # TODO: kargoya verilmiş siparişi reddet
    # TODO: iptal nedenini kaydet
    gonder(istek["musteri"], SABLON_IPTAL, siparis_no=istek["siparis_no"])
