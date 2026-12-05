from .posta import gonder
from .sabitler import SABLON_SIPARIS


# TODO: stok kontrolü yap
def olustur(istek):
    # TODO: adet negatif olamaz
    toplam = istek["adet"] * istek["birim_fiyat"]
    # TODO: KDV hesabı eksik
    gonder(istek["musteri"], SABLON_SIPARIS, toplam=toplam)
    return toplam
