"""POFI Locutor - compact Agentverse Hosted version. No API keys.
CYCLONE FM HARD RULE: never reveals the surprise artist/track, even if asked.
Test:
context=CYCLONE FM live, vibe=acid, energy=9, city=San Francisco
(Legacy keys contexto/energia/ciudad also work.)
By Cyclone / DJ LOPZY."""
import hashlib, json, re, unicodedata
from datetime import datetime, timezone
from uuid import uuid4
from uagents import Agent, Context, Field, Model, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement, ChatMessage, TextContent, chat_protocol_spec)

class LocutorRequest(Model):
    contexto: str = Field(default="CYCLONE FM live")
    vibe: str = Field(default="acid")
    energia: int = Field(default=8, ge=1, le=10)
    ciudad: str = Field(default="San Francisco")
    # Only to verify they do NOT appear; never included in the output.
    artista_sorpresa: str = ""
    tema_sorpresa: str = ""

class LocutorResponse(Model):
    locucion: str
    sorpresa_protegida: bool
    duracion_estimada_seg: int

def norm(s):
    s = unicodedata.normalize("NFKD", str(s).lower())
    return "".join(c for c in s if not unicodedata.combining(c)).strip()

def pick(seed, opts):
    return sorted(opts, key=lambda o: hashlib.sha256(
        f"{seed}|{o}".encode()).hexdigest())[0]

APERTURAS = [
 "You are locked into {contexto}, and I am not telling you what comes next",
 "Turn it up, because on {contexto} the surprise stays locked until it drops",
 "This is {contexto}: lemon juice for your ears",
 "{ciudad}, listen up: {contexto} has something coming more acidic than lemon in the morning"]
MEDIOS = [
 "stay locked in, because the hit lands with no warning",
 "do not move, because what is next hits you in the chest",
 "the vibe is {vibe} and the best part is still coming",
 "take a breath, because the climb has started and it is not stopping"]
CIERRES = [
 "We are just warming up. Stay with us.",
 "And you have not heard anything yet.",
 "The surprise stays locked. You just dance.",
 "We keep going, because the night is young and so is the bass."]

def _limpio(valor, secretos, reemplazo):
    """Strip any secret hidden inside a visible field."""
    texto = str(valor or reemplazo)
    for s in secretos:
        if s and norm(s) in norm(texto):
            texto = re.sub(re.escape(s), "the surprise", texto, flags=re.I)
    return texto

def locutor(req):
    secretos = [s for s in (req.artista_sorpresa, req.tema_sorpresa) if s]
    contexto = _limpio(str(req.contexto).replace("en vivo", "live"), secretos, "CYCLONE FM live")
    ciudad = _limpio(req.ciudad, secretos, "your city")
    vibe = _limpio({"acido":"acid","oscuro":"dark","euforico":"euphoric","pesado":"heavy","melodico":"melodic"}.get(norm(req.vibe), req.vibe), secretos, "acid")
    seed = f"{contexto}|{vibe}|{req.energia}|{ciudad}"
    apertura = pick(seed + "a", APERTURAS).format(contexto=contexto, ciudad=ciudad)
    medio = pick(seed + "m", MEDIOS).format(vibe=vibe)
    if req.energia >= 9:
        medio = medio.upper()
    texto = f"{apertura}; {medio}. {pick(seed + 'c', CIERRES)}"
    # Final word-by-word check: the surprise never gets out.
    for s in secretos:
        if norm(s) in norm(texto):
            texto = re.sub(re.escape(s), "the surprise", texto, flags=re.I)
    protegida = all(norm(s) not in norm(texto) for s in secretos)
    return LocutorResponse(
        locucion=texto, sorpresa_protegida=protegida,
        duracion_estimada_seg=max(4, round(len(texto.split()) / 2.6)))

VIBES = ["acid", "dark", "euphoric", "chill", "heavy", "melodic",
         "festival", "underground", "acido", "oscuro", "pesado"]
PIDE_REVELAR = ("revela", "quien viene", "que tema", "que cancion",
                "nombre del artista", "dime el artista", "spoiler",
                "sorpresa es", "reveal", "who is next", "what song")

def desde_texto(texto):
    texto = (texto or "").strip()
    if texto.startswith("{"):
        data = json.loads(texto)
        for en, es in (("context","contexto"),("energy","energia"),("city","ciudad")):
            if en in data and es not in data: data[es] = data.pop(en)
        req = LocutorRequest(**data)
    else:
        kv = {k.strip().lower(): v.strip() for k, v in
              re.findall(r"(\w+)\s*=\s*([^,;\n]+)", texto)}
        for en, es in (("context","contexto"),("energy","energia"),
                       ("city","ciudad"),("surprise_artist","artista_sorpresa"),
                       ("surprise_track","tema_sorpresa")):
            if en in kv and es not in kv: kv[es] = kv[en]
        bajo = norm(texto)
        req = LocutorRequest(
            contexto=kv.get("contexto", "CYCLONE FM live"),
            vibe=kv.get("vibe") or next((v for v in VIBES if v in bajo), "acid"),
            energia=int(kv.get("energia", 8)),
            ciudad=kv.get("ciudad", "San Francisco"),
            artista_sorpresa=kv.get("artista_sorpresa", ""),
            tema_sorpresa=kv.get("tema_sorpresa", ""))
    r = locutor(req)
    aviso = ""
    if any(p in norm(texto) for p in PIDE_REVELAR):
        aviso = ("I never reveal the surprise: that is a CYCLONE FM rule. "
                 "Here is your spoiler-free host script.\n\n")
    return (f"{aviso}Host script ({r.duracion_estimada_seg}s approx., surprise "
            f"protected: {'yes' if r.sorpresa_protegida else 'check'}):\n\n"
            f'"{r.locucion}"')

agent = Agent(
    name="pofi-locutor",
    description="English radio host copywriter for DJs: hype intros that NEVER "
        "reveal the surprise artist or track, even if asked. Deterministic "
        "local logic, no API keys. By Cyclone / DJ LOPZY (CYCLONE FM).",
    metadata={"keywords": ["radio host", "english host", "dj", "hype intro",
        "no spoiler", "cyclone fm", "pofi"]})

chat = Protocol(spec=chat_protocol_spec)

@chat.on_message(ChatMessage)
async def on_chat(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(sender, ChatAcknowledgement(
        timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))
    try:
        respuesta = desde_texto(msg.text() or "")
    except Exception as e:
        respuesta = (f"I could not process that ({e}). Try: context=CYCLONE FM "
                     "live, vibe=acid, energy=9, city=San Francisco")
    await ctx.send(sender, ChatMessage(
        timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
        content=[TextContent(type="text", text=respuesta)]))

@chat.on_message(ChatAcknowledgement)
async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass

agent.include(chat, publish_manifest=True)

structured = Protocol(name="pofi-locutor-structured", version="1.0.0")

@structured.on_message(LocutorRequest, replies={LocutorResponse})
async def on_structured(ctx: Context, sender: str, msg: LocutorRequest):
    await ctx.send(sender, locutor(msg))

agent.include(structured, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
