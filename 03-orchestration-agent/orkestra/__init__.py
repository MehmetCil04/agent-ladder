import os

# Kayıt dosyasından yalnız düz veri okunur; "dosyadan Python nesnesi yarat" kapısı kapalı.
os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")
# İzler dışarı (LangSmith) gönderilmesin; açmak bilinçli karar olsun.
os.environ.setdefault("LANGSMITH_TRACING", "false")
